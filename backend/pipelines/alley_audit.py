"""Inspect wards without named alleys using local OSM ways, without inventing road names."""

import argparse
import csv
import gzip
import json
import os
import re
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unicodedata import normalize

import shapely as sh

from pipelines.load.common import DATA_DIR

PREFIX = re.compile(r"^(?:(?:ngõ|ngách|nghách|hẻm|kiệt)(?=\s|\d|$)|ng\.(?=\s*\d))")
Way = tuple[int, str, bool, bool, Any]


def named(value: str | None) -> bool:
    return bool(PREFIX.match(normalize("NFC", (value or "").casefold().strip())))


def streets(path: Path) -> Iterator[Way]:
    with gzip.open(path, "rt", encoding="utf8") as fh:
        for line in fh:
            wid, name, kind, _, _, _, service, wkt = json.loads(line)
            yield (
                int(wid),
                name or "",
                service == "alley",
                kind in ("residential", "living_street"),
                sh.from_wkt(wkt),
            )


def supplement(pbf: Path) -> Iterator[Way]:
    import osmium

    source = (
        osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY)
        .with_locations("sparse_mem_array")
        .with_filter(osmium.filter.KeyFilter("highway"))
    )
    for w in source:
        if not isinstance(w, osmium.osm.Way):
            continue
        tags = w.tags
        name = next(
            (
                v
                for k in ("name", "name:vi", "alt_name", "official_name", "loc_name")
                if named(v := tags.get(k, ""))
            ),
            "",
        )
        tagged = tags.get("service") == "alley"
        if not (tagged or name) or len(w.nodes) < 2 or not all(n.location.valid() for n in w.nodes):
            continue
        yield w.id, name or "", tagged, False, sh.LineString([(n.lon, n.lat) for n in w.nodes])


def inspect(wards: dict[str, Any], ways: Iterator[Way]) -> dict[str, dict[str, Any]]:
    keys = list(wards)
    index = sh.STRtree(list(wards.values()))
    rows: dict[str, dict[str, Any]] = {
        code: dict(ways=0, unnamed_local=0, named=[], tagged=[]) for code in keys
    }
    seen: set[tuple[str, int]] = set()
    for wid, name, tagged, local, geometry in ways:
        for i in index.query(geometry):
            code = keys[i]
            if (code, wid) in seen or geometry.intersection(wards[code]).length <= 0:
                continue
            seen.add((code, wid))
            row = rows[code]
            row["ways"] += 1
            row["unnamed_local"] += int(local and not name.strip())
            if named(name):
                row["named"].append(wid)
            if tagged:
                row["tagged"].append(wid)
    return rows


def audit(root: Path, pbf: Path | None) -> dict[str, Any]:
    with (root / "exports/hanoi/ma_tran_126.csv").open(encoding="utf-8-sig", newline="") as f:
        matrix = list(csv.DictReader(f))
    if len(matrix) != 126 or len({r["ma_xa"] for r in matrix}) != 126:
        raise ValueError("Invalid matrix")
    missing = {r["ma_xa"]: r["ten"] for r in matrix if int(r["ngo_co_ten"]) == 0}
    raw = root / "raw"
    items = json.loads((raw / "hn_126_danso_2025.geojson").read_text("utf-8-sig"))["features"]
    wards = {
        i["properties"]["ma_xa"]: sh.geometry.shape(i["geometry"])
        for i in items
        if i["properties"]["ma_xa"] in missing
    }
    if wards.keys() != missing.keys():
        raise ValueError("Missing ward polygon")
    results = inspect(wards, streets(raw / "hanoi_roads.jsonl.gz"))
    check = inspect(wards, supplement(pbf)) if pbf and wards else {}
    return dict(
        version=1,
        source="© OpenStreetMap contributors · ODbL",
        pbf_checked=bool(pbf and wards),
        rows=[dict(code=k, name=v, **results[k], crosscheck=check.get(k)) for k, v in missing.items()],
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pbf", type=Path)
    cli.add_argument("--apply", action="store_true")
    args = cli.parse_args()
    report = audit(DATA_DIR, args.pbf)
    if args.apply:
        target = DATA_DIR / "processed/alley_audit.json"
        target.parent.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as tmp:
            file = Path(tmp) / target.name
            file.write_text(json.dumps(report, ensure_ascii=False), encoding="utf8")
            os.replace(file, target)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
