"""Export the actual geometry of short, connected named lanes, never a company position."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import shapely

from pipelines.hanoi_import import rows
from pipelines.load.common import RAW_DIR


def line_for(parts: list[Any]) -> Any:
    if not parts:
        return None
    line = shapely.line_merge(shapely.union_all(parts))
    if line.geom_type != "LineString" or line.is_ring or not line.is_simple:
        return None
    # Use a conservative upper bound for the local length in metres.
    if not 0 < line.length * 111400 <= 250:
        return None
    return line


def export(folder: Path, raw: Path) -> dict[str, int]:
    by_name: dict[tuple[str, tuple[int, ...]], set[str]] = defaultdict(set)
    with (folder / "tuyen_tham_chieu.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["ten_tuyen"].startswith("ngõ "):
                ways = tuple(sorted({int(i) for i in r["osm_way_ids"].split("|")}))
                by_name[r["ten_tuyen"], ways].add(r["site_id"])
    required = {oid for _, ways in by_name for oid in ways}
    lines = {
        oid: shapely.from_wkt(wkt)
        for oid, *_, wkt in rows(raw / "hanoi_roads.jsonl.gz", 8)
        if oid in required
    }
    if set(lines) != required:
        raise ValueError("The road extract does not match this export")
    features = []
    total = 0
    for (name, ids), sites in by_name.items():
        line = line_for([lines[i] for i in ids])
        if line is None:
            continue
        total += len(sites)
        features.append(
            {
                "type": "Feature",
                "geometry": json.loads(shapely.to_geojson(line)),
                "properties": {
                    "name": name,
                    "site_ids": sorted(sites),
                    "osm_way_ids": ids,
                    "precision": "alley_only",
                    "attribution": "© OpenStreetMap contributors, ODbL 1.0",
                },
            }
        )
    (folder / "ngo_tham_chieu.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False), "utf8"
    )
    return {"alley_lines": len(features), "records_with_alley_only": total}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()
    print(export(args.folder, args.dir))
