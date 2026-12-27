"""Read-only checks. A point inside its ward is not proof of a registered office."""

import json
import sqlite3
from functools import lru_cache
from pathlib import Path

import shapely
from shapely.geometry import shape

from app.core.datafiles import ready
from pipelines.load.common import RAW_DIR

NUMBERED = "((layer='base' AND method IN ('A','V','preferred')) OR (layer='additional' AND method IN ('address','consensus','brand','unit','shared','precise','preferred')))"
BOUNDARIES = RAW_DIR / "hn_126_danso_2025.geojson"


@lru_cache(maxsize=2)
def polygons(path: Path, mtime: int, size: int):
    features = json.loads(path.read_text("utf8"))["features"]
    geoms = {item["properties"]["ma_xa"]: shape(item["geometry"]) for item in features}
    if not geoms or len(geoms) != len(features) or any(g.is_empty or not g.is_valid for g in geoms.values()):
        raise ValueError("Invalid boundaries")
    shapely.prepare(list(geoms.values()))
    return geoms


def audit(db: sqlite3.Connection, path: Path = BOUNDARIES):
    try:
        st = ready(path).stat()
        geoms = polygons(path, st.st_mtime_ns, st.st_size)
    except (OSError, ValueError, TypeError, KeyError, shapely.errors.ShapelyError):
        geoms = {}
    rows: dict[str, dict[str, int]] = {}
    locations = set()
    approved = set()
    numbered = set()
    sql = f"""SELECT ward,lon,lat,count(*),sum(verified),sum({NUMBERED}) FROM records
    WHERE layer IN ('base','additional') GROUP BY ward,lon,lat"""
    for code, x, y, n, v, m in db.execute(sql):
        item = rows.setdefault(
            code, dict(records=0, positions=0, approved=0, numbered=0, unchecked=0, outside=0)
        )
        item["records"] += n
        item["approved"] += v
        item["numbered"] += m
        if x is None or y is None:
            item["unchecked"] += n
            continue
        locations.add((x, y))
        item["positions"] += 1
        if v:
            approved.add((x, y))
        if m:
            numbered.add((x, y))
        if code not in geoms:
            item["unchecked"] += n
        elif not geoms[code].covers(shapely.Point(x, y)):
            item["outside"] += n
    return dict(
        wards=rows,
        positions=len(locations),
        approved_positions=len(approved),
        numbered_positions=len(numbered),
        **{
            k: sum(r[k] for r in rows.values())
            for k in ("records", "approved", "numbered", "unchecked", "outside")
        },
    )
