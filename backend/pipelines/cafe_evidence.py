"""Đối chiếu trực tuyến các điểm cà phê giữa những nguồn độc lập, thay cho việc đi tận nơi.

  python -m pipelines.cafe_evidence [--apply]

Một quán "có nguồn thứ hai" khi nguồn khác ghi cùng tên trong vòng 80 m. Đây KHÔNG phải xác minh thực
địa: hai nguồn có thể cùng cũ. Vì vậy lệnh không đụng tới cột pois.verified.
"""

import argparse
import gzip
import json
import os
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from pipelines.load.common import DATA_DIR
from pipelines.location_match import meters
from pipelines.outlet_dedup import clean

NEAR_M = 80
RECENT = "2025-01-01"
# Từ chung trong tên quán; bỏ đi để "Micasa - Tea & Coffee" khớp "Micasa" mà không khớp mọi quán cà phê.
COMMON = frozenset(
    [
        "cafe",
        "coffee",
        "ca",
        "phe",
        "tea",
        "quan",
        "tra",
        "the",
        "and",
        "house",
        "sua",
        "tiem",
        "drink",
        "ha",
        "noi",
        "hanoi",
    ]
)
Row = dict[str, Any]


def core(name: str) -> list[str]:
    return [t for t in clean(name).split() if t not in COMMON]


def alike(a: str, b: str) -> bool:
    """Phần riêng của hai tên bằng nhau, hoặc tên này nằm trọn trong tên kia."""
    x, y = core(a), core(b)
    if min(len("".join(x)), len("".join(y))) < 4:
        return False
    return "".join(x) == "".join(y) or set(x) <= set(y) or set(y) <= set(x)


class Near:
    """Tra các điểm quanh một tọa độ bằng ô khoảng 200 m."""

    def __init__(self, rows: Iterable[Row]):
        self.cells: dict[tuple[int, int], list[Row]] = defaultdict(list)
        for r in rows:
            self.cells[int(r["x"] * 500), int(r["y"] * 500)].append(r)

    def match(self, p: Row) -> bool:
        i, j = int(p["x"] * 500), int(p["y"] * 500)
        return any(
            meters((p["x"], p["y"]), (r["x"], r["y"])) <= NEAR_M and alike(p["name"], r["name"])
            for a in (i - 1, i, i + 1)
            for b in (j - 1, j, j + 1)
            for r in self.cells.get((a, b), ())
        )


def lines(path: Path) -> Iterable[Any]:
    with gzip.open(path, "rt", encoding="utf8") as fd:
        yield from map(json.loads, fd)


def food(row: list[Any]) -> bool:
    return bool(row[5]) and row[5][0] == "food_and_drink" and not (row[8] and "closed" in row[8])


def compare(points: dict[str, list[Row]], osm: list[Row], overture: Iterable[Row], official: Iterable[Row]):
    """Kết quả từng quán và tổng theo phường, tách riêng hai nguồn vì tỷ lệ của chúng khác nhau."""
    live = {r["id"]: r for r in osm}
    other = {"osm": Near(overture), "market": Near(r for r in osm if r["name"])}
    shops = Near(official)
    result: dict[str, Row] = {}
    wards: dict[str, Row] = {}
    for ward, rows in points.items():
        total = {s: Counter[str]() for s in other}
        for p in rows:
            now, count = live.get(p["id"], {}), total[p["source"]]
            count["total"] += 1
            count["unnamed"] += not p["name"]
            found = dict(
                second=bool(p["name"]) and other[p["source"]].match(p),
                official=bool(p["name"])
                and not p["id"].startswith("ATP-")
                and shops.match(p)
                or p["id"].startswith("ATP-"),
                checked=now.get("checked", "") >= RECENT,
            )
            for key, hit in found.items():
                count[key] += hit
            count["supported"] += any(found.values())
            count["gone"] += p["source"] == "osm" and not now
            result[p["id"]] = dict(ward=ward, name=p["name"], source=p["source"], **found) | {
                k: now[k] for k in ("edited", "checked_on", "takeaway", "hours") if now.get(k)
            }
        wards[ward] = {s: dict(c) for s, c in total.items()}
    return result, wards


def build(root: Path = DATA_DIR, *, apply: bool = False) -> Row:
    raw = root / "raw"
    points = json.loads((root / "processed/coffee.json").read_text("utf8"))["points"]
    osm = [r | dict(checked_on=r["checked"]) for r in lines(raw / "osm_cafes.jsonl.gz")]
    overture = (dict(name=r[1], x=r[6], y=r[7]) for r in lines(raw / "overture_hanoi.jsonl.gz") if food(r))
    shops = (
        dict(name=r["brand"], x=r["x"], y=r["y"])
        for r in lines(raw / "chains_hanoi.jsonl.gz")
        if r["kind"] == "cafe"
    )
    result, wards = compare(points, osm, overture, shops)
    city = {s: dict(sum((Counter(w[s]) for w in wards.values()), Counter[str]())) for s in ("osm", "market")}
    report = dict(
        city=city,
        wards=wards,
        osm_live=len(osm),
        osm_edited_recent=sum(r["edited"] >= RECENT for r in osm),
        osm_takeaway=sum(r["takeaway"] in ("yes", "only") for r in osm),
        osm_hours=sum(bool(r["hours"]) for r in osm),
        points=result,
    )
    if apply:
        target = root / "processed/cafe_evidence.json"
        part = target.with_suffix(".part")
        part.write_text(json.dumps(report, ensure_ascii=False), "utf8")
        os.replace(part, target)
    return report


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--apply", action="store_true", help="ghi tệp; mặc định chỉ chạy thử")
    done = build(apply=cli.parse_args().apply)
    print({k: v for k, v in done.items() if k not in ("wards", "points")}, done["wards"].get("00166"))
