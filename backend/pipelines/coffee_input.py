import gzip
import json
import sqlite3
from pathlib import Path
from typing import Any

from pipelines.location_match import Geography
from pipelines.outlet_dedup import clean

Row = dict[str, Any]


def collect(root: Path, db: sqlite3.Connection):
    geo = Geography(root / "raw", {})
    anchors = []
    points: list[Row] = []
    with gzip.open(root / "raw/hanoi_pois.jsonl.gz", "rt", encoding="utf8") as fd:
        for rid, name, category, x, y in map(json.loads, fd):
            if category not in {"cafe", "education", "office", "market", "transit"}:
                continue
            ward = geo.ward((x, y))
            if not ward:
                continue
            if category == "cafe":
                points.append(dict(id=rid, name=name or "", ward=ward, x=x, y=y, source="osm"))
            else:
                anchors.append(dict(name=name or category, category=category, x=x, y=y))
    for rid, name, ward, x, y in db.execute(
        "select id,name,ward,lon,lat from records where layer='food' and subtype in ('coffee_shop','cafe') order by id"
    ):
        if geo.ward((x, y)) != ward:
            raise ValueError("Invalid ward")
        points.append(dict(id=rid, name=name or "", ward=ward, x=x, y=y, source="market"))
    for p in points:
        p["key"] = clean(p["name"])
    return points, anchors
