"""Read local map layers, reconcile distinct sites and export an internal GIS snapshot."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from app.api.v1.endpoints.companies import company_map, map_coverage
from app.api.v1.endpoints.guides import guides
from app.api.v1.endpoints.references import coverage, references

Item = dict[str, Any]
PRIORITY = "VABCIEFGQNZLT"
LABELS = {
    "V": "Đã duyệt",
    "A": "Khớp OSM",
    "B": "Tham khảo địa chỉ",
    "C": "Tham khảo địa chỉ hoặc tòa nhà",
    "I": "Nội suy",
    "E": "Ước tính",
    "F": "Đại diện ngõ ngắn",
    "G": "Lối vào ngõ",
    "Q": "Cần kiểm tra",
    "N": "Số nhà lân cận",
    "Z": "Địa danh",
    "L": "Mốc địa bàn",
    "T": "Đại diện đoạn đường",
}


def group(tier: str) -> str:
    if tier in {"V", "A", "B", "C", "I", "E"}:
        return "address"
    if tier in {"F", "G", "Q"}:
        return "guide"
    if tier not in {"N", "Z", "T", "L"}:
        raise ValueError("Unknown tier")
    return "reference"


def fetch() -> list[Item]:
    result = []
    for layer in ("address", "guide", "reference"):
        offset = 0
        while True:
            if layer == "address":
                data = company_map(tier=["V", "A", "B", "C", "I", "E"], limit=2000, offset=offset)
            elif layer == "guide":
                data = guides(tier=["F", "G", "Q"], include_recovered=True, limit=2000, offset=offset)
            else:
                data = references(limit=2000, offset=offset)
            for item in data["features"]:
                p = item["properties"]
                if group(p["tier"]) != layer or (p["verified"] is not (p["tier"] == "V")):
                    raise ValueError("Incorrect point type")
                if layer != "address" and (
                    p["is_address"] is not False or p["requires_confirmation"] is not True
                ):
                    raise ValueError("Unmarked reference")
                p.update(category=layer, is_address=layer == "address", description=LABELS[p["tier"]])
                result.append(item)
            offset += len(data["features"])
            if not data["has_more"]:
                if offset != data["total"]:
                    raise ValueError("Incomplete map export")
                break
            if not data["features"]:
                raise ValueError("Broken pagination")
    return result


def reconcile(features: list[Item], stats: Item) -> dict[str, list[Item]]:
    by_site: dict[str, list[Item]] = defaultdict(list)
    xy: dict[str, set[tuple[float, float]]] = defaultdict(set)
    per_ward: dict[str, set[str]] = defaultdict(set)
    seen = set()
    tiers: Counter[str] = Counter()
    for f in features:
        p = f["properties"]
        sid, code, tier = p["site_id"], p["ward_code"], p["tier"]
        point = tuple(f["geometry"]["coordinates"])
        if (
            f["geometry"]["type"] != "Point"
            or len(point) != 2
            or not (105 < point[0] < 107 and 20 < point[1] < 22)
        ):
            raise ValueError("Expected a Hanoi point")
        if (sid, tier) in seen:
            raise ValueError("Duplicate site and tier")
        seen.add((sid, tier))
        if by_site[sid]:
            first = by_site[sid][0]["properties"]
            if (
                group(tier) != "guide"
                or group(first["tier"]) != "guide"
                or any(p[k] != first[k] for k in ("name", "address", "ward_code"))
            ):
                raise ValueError("Overlapping or stale site evidence")
        by_site[sid].append(f)
        xy[code].add(point)
        per_ward[code].add(sid)
        tiers[tier] += 1
    counts = stats["summary"]
    if (
        len(by_site) != counts["point_sites"]
        or len(set().union(*xy.values())) != counts["positions"]
        or len(per_ward) != counts["point_wards"]
        or tiers != stats["tiers"]
    ):
        raise ValueError("Snapshot does not match published coverage")
    samples = set()
    for w in stats["wards"]:
        code = w["ward"]
        if len(per_ward[code]) != w["point_sites"] or len(xy[code]) != w["positions"]:
            raise ValueError("Ward coverage mismatch")
        for row in w["samples"]:
            if row["site_id"] in by_site or row["site_id"] in samples:
                raise ValueError("Area sample counted as a site or repeated")
            samples.add(row["site_id"])
    if len(samples) != counts["sample_sites"]:
        raise ValueError("Area sample count mismatch")
    return by_site


def safe(value: Any) -> Any:
    return (
        "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "@", "+", "-")) else value
    )


def write_csv(path: Path, rows: list[Item]) -> None:
    if not rows:
        raise ValueError("Empty export")
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: safe(v) for k, v in row.items()})


def export(target: Path) -> Item:
    if target.exists():
        raise FileExistsError(target)
    stats = coverage()
    features = fetch()
    by_site = reconcile(features, stats)
    counts = stats["summary"]
    if counts["address_sites"] != map_coverage(include_extended=True)["summary"]["address_sites"]:
        raise ValueError("Address totals changed")
    names = {w["ward"]: w["name"] for w in stats["wards"]}
    sites = []
    for sid, items in sorted(by_site.items()):
        items.sort(key=lambda item: PRIORITY.index(item["properties"]["tier"]))
        point = items[0]
        p = point["properties"]
        lon, lat = point["geometry"]["coordinates"]
        sites.append(
            dict(
                site_id=sid,
                ten=p["name"],
                dia_chi=p["address"],
                ma_xa=p["ward_code"],
                phuong_xa=names[p["ward_code"]],
                lop=p["tier"],
                loai_diem=p["description"],
                kinh_do=lon,
                vi_do=lat,
                da_duyet="Có" if p["verified"] else "Không",
                y_nghia="Điểm địa chỉ" if p["is_address"] else "Chỉ dẫn, không phải địa chỉ doanh nghiệp",
                nhan=p["label"],
                phuong_phap=p["method"],
                suy_doan_ngach="Có" if p.get("recovered") else "Không",
                cac_lop=" | ".join(i["properties"]["tier"] for i in items),
                osm_ids=" | ".join(p["osm_ids"]),
                nguon=p["attribution"],
            )
        )
    wards = [
        dict(
            ma_xa=w["ward"],
            ten=w["name"],
            ho_so_co_diem=w["point_sites"],
            vi_tri=w["positions"],
            diem_dia_chi=w["address_sites"],
            chi_dan_ngo=w["guide_sites"],
            moc_tham_khao=w["reference_sites"],
            mau_khong_co_diem=w["sample_sites"],
        )
        for w in stats["wards"]
    ]
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        folder = Path(tmp) / "export"
        folder.mkdir()
        write_csv(folder / f"Ho_so_hien_thi_Ha_Noi_{len(sites)}.csv", sites)
        write_csv(folder / "Do_phu_xa_phuong_Ha_Noi.csv", wards)
        (folder / "Diem_hien_thi_Ha_Noi.geojson").write_text(
            json.dumps(
                dict(type="FeatureCollection", features=features),
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ),
            "utf8",
        )
        (folder / "Do_phu_Ha_Noi.json").write_text(
            json.dumps(stats, ensure_ascii=False, indent=2, allow_nan=False), "utf8"
        )
        folder.rename(target)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    print(export(parser.parse_args().target))
