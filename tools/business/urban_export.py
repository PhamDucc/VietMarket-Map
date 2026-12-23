"""Enrich a matched directory snapshot offline, without changing the source files."""

import argparse
import gzip
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import shapely as sh
from company_map import Matcher, read_csv
from location_checks import historic_name
from place_index import meters, rows
from toa_do import cleanq
from urban_address import direct, numbers_index, urban_key
from urban_buildings import building_reference
from urban_interpolation import estimate

BASE = "company_map.jsonl.gz"
EXTRA = "company_extension.jsonl.gz"
IDENTITY = ("ten", "ma_so", "dia_chi")


def snapshot(folder):
    directory = {}
    for r in read_csv(folder / "danh_ba_tong_hop.csv"):
        sid = r["site_id"]
        if not sid or sid in directory:
            raise ValueError("Missing or duplicate directory ID")
        directory[sid] = r

    def load(name):
        records = {}
        for item in rows(folder / name):
            sid = item["site_id"]
            if (
                sid in records
                or sid not in directory
                or any(item[k] != directory[sid][k] for k in IDENTITY)
            ):
                raise ValueError(f"Duplicate or stale record in {name}")
            records[sid] = item
        return records

    base, extra = load(BASE), load(EXTRA)
    if not directory or directory.keys() != base.keys():
        raise ValueError("Incomplete base snapshot")
    for sid, row in extra.items():
        if (row["location"] or {}).get("tier") != "E" or (
            base[sid]["location"] or {}
        ).get("tier") not in (None, "R", "Z", "N"):
            raise ValueError("Invalid or overlapping extension")
    return directory, base, extra


def enrich(directory, base, extra, matcher, numbers, wards):
    counts = Counter()
    for sid, item in base.items():
        row = directory[sid]
        previous = item["location"] or {}
        if (
            sid in extra
            or previous.get("tier") not in (None, "R", "N", "Z")
            or row["trang_thai_vi_tri"] != "chua_co_diem"
            or not row["dia_chi"].strip()
        ):
            continue
        counts["pending"] += 1
        address = cleanq(row["dia_chi"])
        if not historic_name(address).startswith("phuong "):
            continue
        regions = matcher.geo.regions(address)
        if len(regions) != 1:
            continue
        rid, region = regions[0]
        key = urban_key(address)
        if key and previous.get("tier") == "R" and previous["label"] != key[1]:
            continue
        loc = building_reference(matcher, address, region)
        if not loc and key:
            loc = direct(matcher, numbers, address, key, region) or estimate(
                matcher.geo, numbers, matcher.junctions, key, region
            )
        if not loc or loc["ward_code"] not in wards:
            continue
        if previous.get("ward_code") and previous["ward_code"] != loc["ward_code"]:
            continue
        loc["historic_id"] = rid
        counts[loc["reason"]] += 1
        if loc["tier"] == "E":
            extra[sid] = {**item, "location": loc}
        else:
            item["location"] = loc
    return counts


def evaluate(matcher, numbers, wards):
    """Leave out one mapped address at a time. The target ward is treated as known."""
    index = dict(numbers)
    errors = defaultdict(list)
    for key, values in numbers.items():
        if len(values) != 1 or key in matcher.junctions:
            continue
        actual = values[0]
        code = matcher.geo.ward(*actual[-2:])
        if code not in wards:
            continue
        del index[key]
        result = estimate(
            matcher.geo, index, matcher.junctions, key, matcher.geo.wards[code]
        )
        index[key] = values
        if result and actual[0] not in result["osm_ids"]:
            delta = meters(actual, sh.from_wkt(result["wkt"]).coords[0])
            errors[result["reason"]].append(delta)
    return {
        k: {
            "count": len(v),
            "median_m": round(statistics.median(v), 1),
            "p90_m": round(sorted(v)[(9 * len(v) - 1) // 10], 1),
            "over_100m": sum(d > 100 for d in v),
        }
        for k, v in errors.items()
    }


def export(folder, raw, output, holdout=False):
    if output.exists():
        raise ValueError("Choose a new directory for both output layers")
    directory, base, extra = snapshot(folder)
    matcher = Matcher(raw)
    numbers = numbers_index(matcher)
    features = json.loads((raw / "hn_126_danso_2025.geojson").read_text("utf-8-sig"))[
        "features"
    ]
    wards = {
        f["properties"]["ma_xa"]
        for f in features
        if f["properties"]["ten"].lower().startswith("phường ")
    }
    if not wards:
        raise ValueError("Missing urban boundaries")
    summary = dict(enrich(directory, base, extra, matcher, numbers, wards))
    if holdout:
        summary["holdout"] = evaluate(matcher, numbers, wards)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "maps"
        staged.mkdir()
        for name, layer in ((BASE, base), (EXTRA, extra)):
            with gzip.open(staged / name, "wt", encoding="utf8") as stream:
                for item in layer.values():
                    stream.write(
                        json.dumps(item, ensure_ascii=False, allow_nan=False) + "\n"
                    )
        staged.rename(output)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--holdout", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(export(args.folder, args.raw, args.output, args.holdout), indent=2)
    )
