"""Dựng processed/market_expansion.sqlite từ dữ liệu mở: Overture Maps và cửa hàng chính hãng (AllThePlaces).

Dùng khi máy không có hai gói thị trường nội bộ của nhóm. Tệp này KHÁC gói đó: không có giá thuê,
giá bán, nhà ở, chỉ tiêu kinh tế.
Đầu vào do tools/business/overture_fetch.py và extra_fetch.py tải.
"""

import argparse
import gzip
import json
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import shapely
from shapely.geometry import shape

from app.services.expansion import LAYERS, fold
from pipelines.load.common import DATA_DIR
from pipelines.location_match import meters
from pipelines.market_expansion import SCHEMA, text, validate_geography
from pipelines.outlet_dedup import clean

ORIGIN = "open_overture"
MIN_SCORE = 0.7
# Nhiều cơ sở khác nhau trùng khít một tọa độ là vị trí mặc định (ví dụ tâm Hà Nội), không phải địa chỉ.
MAX_STACK = 10
SAME_PLACE_M = 60
CELL_ID = re.compile(r"[0-9a-f]{15}")
GROUPS = {
    "food_and_drink": ("food", "food"),
    "shopping": ("retail", "retail"),
    "lifestyle_services": ("retail", "lifestyle_hospitality"),
    "lodging": ("retail", "lifestyle_hospitality"),
    "education": ("education", "education"),
    "health_care": ("health", "health"),
    "services_and_business": ("business", "service"),
    "sports_and_recreation": ("business", "recreation"),
    "arts_and_entertainment": ("business", "recreation"),
}
ACCESS = {
    "train_station",
    "bus_station",
    "metro_station",
    "light_rail_and_subway_stations",
    "airport",
    "parking",
    "gas_station",
    "ev_charging_station",
    "government_office",
    "town_hall",
    "police_station",
    "post_office",
    "community_center",
    "library",
    "courthouse",
}
VEHICLES = {"vehicle_service", "travel_service"}
Row = list[Any]


def classify(kind: str | None, tree: list[str] | None) -> tuple[str, str, str] | None:
    """(lớp, nhóm, loại) theo cây ngành của Overture; None khi không thuộc lớp nào của dự án."""
    if not kind or not tree:
        return None
    if kind in ACCESS:
        return "access", "public", kind
    if tree[0] == "travel_and_transportation" and VEHICLES & set(tree):
        return "business", "service", kind
    if tree[0] not in GROUPS:
        return None
    layer, category = GROUPS[tree[0]]
    if layer == "food" and "restaurant" in tree:
        kind = "fast_food" if "fast_food_restaurant" in tree else "restaurant"
    return layer, category, kind


def select(rows: Iterable[Row], tree: shapely.STRtree, wards: list[tuple[str, str]]):
    """Lọc và gộp trùng. Trả về bản ghi theo SCHEMA và số bản ghi bị loại theo lý do."""
    counts: Counter[str] = Counter()
    chosen = []
    for row in rows:
        counts["input"] += 1
        group = classify(row[4], row[5])
        if row[3] is None or row[3] < MIN_SCORE:
            counts["low_confidence"] += 1
        elif row[8] and "closed" in row[8]:
            counts["closed"] += 1
        elif not group:
            counts["other_category"] += 1
        elif not row[9] or not row[10]:
            counts["no_license"] += 1
        else:
            chosen.append((row, group))
    stacks = Counter((round(r[6], 6), round(r[7], 6)) for r, _ in chosen)
    kept: dict[str, list[tuple[float, float]]] = defaultdict(list)
    records = []
    points = shapely.points([(r[6], r[7]) for r, _ in chosen]) if chosen else []
    areas: dict[int, list[int]] = defaultdict(list)
    for i, j in zip(*tree.query(points, predicate="within"), strict=True):
        areas[int(i)].append(int(j))
    for i in sorted(range(len(chosen)), key=lambda k: (-chosen[k][0][3], chosen[k][0][0])):
        row, (layer, category, kind) = chosen[i]
        rid, name, address, score, _, _, x, y, _, dataset, license_, observed, brand = row
        if len(areas[i]) != 1:
            counts["outside_hanoi"] += 1
            continue
        if stacks[round(x, 6), round(y, 6)] > MAX_STACK:
            counts["stacked_position"] += 1
            continue
        key = clean(name)
        if key and any(meters((x, y), other) <= SAME_PLACE_M for other in kept[key]):
            counts["POSSIBLE_DUPLICATE"] += 1
            continue
        kept[key].append((x, y))
        code, ward = wards[areas[i][0]]
        title = text(name)
        place = "" if CELL_ID.fullmatch(address or "") else text(address)
        ident = "OV-" + rid
        search = fold(" ".join([ident, title, place, text(brand), kind.replace("_", " "), ward, category]))
        level = "high" if score >= 0.9 else "medium"
        records.append(
            (ident, 1, layer, category, kind, title, place, code, ward, x, y, round(score, 4), level)
            + ("source_point", f"Overture Maps ({dataset})", license_, observed or "")
            + ("", None, None, None, search, rid, "unknown", 0)
        )
        counts["NEW_UNIQUE"] += 1
    counts["REJECTED"] = counts["input"] - counts["NEW_UNIQUE"] - counts["POSSIBLE_DUPLICATE"]
    return sorted(records), dict(counts)


CHAIN_KINDS = {
    "atm": ("business", "service", "atm"),
    "bank": ("business", "service", "bank"),
    "cafe": ("food", "food", "coffee_shop"),
    "convenience": ("retail", "retail", "convenience_store"),
    "post_office": ("access", "public", "post_office"),
    "restaurant": ("food", "food", "restaurant"),
    "supermarket": ("retail", "retail", "supermarket"),
}
CHAIN_NEAR_M = 100
HANOI = {"hni", "ha noi"}
NEIGHBOURS = re.compile(
    r"\b(bac ninh|bac giang|ha giang|ha nam|hai duong|hai phong|hoa binh|hung yen|ninh binh|phu tho"
    r"|thai nguyen|vinh phuc)\b"
)


def in_hanoi(row: dict[str, Any]) -> bool:
    """Địa chỉ không được thuộc tỉnh khác: vài cửa hàng tỉnh lân cận bị gắn nhầm tọa độ trong Hà Nội."""
    state, address = fold(row["state"]), fold(row["address"])
    if row["id"].startswith(("winmart", "vietnam_post")):
        return state in HANOI
    return "ha noi" in address or not NEIGHBOURS.search(address)


def chains(rows: Iterable[dict[str, Any]], records: list[Any], tree: shapely.STRtree, wards: list):
    """Cửa hàng chính hãng chưa có trong records, cùng số điểm trùng nguồn kia hoặc bị loại."""
    counts: Counter[str] = Counter()
    near: dict[tuple[str, int, int], list[tuple[str, float, float]]] = defaultdict(list)
    for r in records:
        near[r[4] if r[4] == "post_office" else "", int(r[9] * 500), int(r[10] * 500)].append(
            (clean(r[5]), r[9], r[10])
        )
    added: list[Any] = []
    for row in sorted(rows, key=lambda r: r["id"]):
        x, y, brand = row["x"], row["y"], clean(row["brand"])
        group = CHAIN_KINDS.get(row["kind"])
        inside = tree.query(shapely.Point(x, y), predicate="within")
        if not group or not in_hanoi(row) or len(inside) != 1:
            counts["chain_rejected"] += 1
            continue
        post = group[2] == "post_office"
        cells = [(int(x * 500) + i, int(y * 500) + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        around = [p for i, j in cells for p in near["post_office" if post else "", i, j]]
        if any(
            (post or brand.replace(" ", "") in name.replace(" ", ""))
            and meters((x, y), (a, b)) <= CHAIN_NEAR_M
            for name, a, b in around
        ):
            counts["chain_known"] += 1
            continue
        code, ward = wards[int(inside[0])]
        name = "Bưu điện " + row["branch"] if post else row["name"] or row["brand"]
        near["post_office" if post else "", int(x * 500), int(y * 500)].append((clean(name + brand), x, y))
        ident = "ATP-" + row["id"]
        title, place = text(name), text(row["address"])
        search = fold(" ".join([ident, title, place, text(row["brand"]), group[2].replace("_", " "), ward]))
        added.append(
            (ident, 1, *group, title, place, code, ward, x, y, None, "")
            + ("source_point", "Website chính hãng (AllThePlaces)", "CC0-1.0", row["observed"])
            + ("", None, None, None, search, row["id"], "unknown", 0)
        )
        counts["chain_new"] += 1
    return added, dict(counts)


def origin(path: Path) -> str:
    """Nguồn của tệp đang có: chuỗi rỗng khi chưa có tệp, 'package' với gói nội bộ của nhóm."""
    if not path.is_file():
        return ""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return json.loads(db.execute("SELECT payload FROM stats").fetchone()[0]).get("origin", "package")


def build(root: Path = DATA_DIR, *, apply: bool = False) -> dict[str, Any]:
    target = root / "processed/market_expansion.sqlite"
    if apply and origin(target) not in ("", ORIGIN):
        raise SystemExit("Đã có gói thị trường nội bộ của nhóm, không ghi đè.")
    boundaries = root / "raw/hn_126_danso_2025.geojson"
    features = json.loads(boundaries.read_text("utf-8-sig"))["features"]
    wards = [(f["properties"]["ma_xa"], f["properties"]["ten"]) for f in features]
    tree = shapely.STRtree([shape(f["geometry"]) for f in features])
    with gzip.open(root / "raw/overture_hanoi.jsonl.gz", "rt", encoding="utf8") as lines:
        records, counts = select(map(json.loads, lines), tree, wards)
    if not records:
        raise ValueError("Không có bản ghi hợp lệ")
    extra = root / "raw/chains_hanoi.jsonl.gz"
    if extra.is_file():
        with gzip.open(extra, "rt", encoding="utf8") as lines:
            added, more = chains(map(json.loads, lines), records, tree, wards)
        records += added
        counts |= more
    with TemporaryDirectory(dir=target.parent) as tmp:
        path = Path(tmp) / target.name
        with closing(sqlite3.connect(path)) as db:
            db.executescript(SCHEMA)
            db.executemany("INSERT INTO records VALUES (" + ",".join("?" * len(records[0])) + ")", records)
            validate_geography(db, boundaries)
            db.executescript("""
                CREATE INDEX by_layer ON records(layer,ward);
                CREATE INDEX by_ward ON records(ward);
                CREATE INDEX by_coord ON records(layer,lon,lat);
            """)
            per_layer = Counter(r[2] for r in records)
            placed = Counter(r[2] for r in records if r[9] is not None)
            summary = dict(
                origin=ORIGIN,
                batches=[counts],
                total=len(records),
                points=placed.total(),
                layers=[
                    dict(key=k, label=LAYERS[k], total=n, points=placed[k])
                    for k, n in sorted(per_layer.items())
                ],
                wards=db.execute(
                    "SELECT DISTINCT ward,ward_name FROM records WHERE ward<>'' ORDER BY ward_name"
                ).fetchall(),
                sources=db.execute("SELECT DISTINCT source,license FROM records ORDER BY source").fetchall(),
            )
            db.execute("INSERT INTO stats VALUES (?)", (json.dumps(summary, ensure_ascii=False),))
            db.commit()
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError("Tệp dựng bị lỗi")
        if apply:
            os.replace(path, target)
    return summary


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--apply", action="store_true", help="ghi tệp; mặc định chỉ chạy thử")
    result = build(apply=cli.parse_args().apply)
    print({k: result[k] for k in ("total", "batches", "layers")}, len(result["wards"]), "xã/phường")
