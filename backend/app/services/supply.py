"""Offline competitive supply. Never add the overlapping OSM and outlet totals."""

import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from functools import lru_cache
from typing import Any, Literal

import shapely as sh
from fastapi import HTTPException
from shapely.geometry import shape

from app.core.datafiles import ready
from app.services.coffee_cache import snapshot
from pipelines.load.common import DATA_DIR

Source = Literal["osm", "merged", "strict"]
LABEL = {"osm": "OSM", "merged": "Cà phê hợp nhất", "strict": "Cà phê loại mốc nghi trùng"}
Row = dict[str, Any]


def cafes(source: Source) -> dict[str, list[Row]]:
    data = snapshot()
    near = set(data["near"])
    return {
        code: [
            p
            for p in points
            if (source != "strict" or p["id"] not in near) and (source != "osm" or p["source"] == "osm")
        ]
        for code, points in data["points"].items()
    }


def replace_supply(rows: list[Row], source: Source) -> None:
    if source == "osm":
        return
    groups = cafes(source)
    for r in rows:
        points = groups.get(r["ward"], [])
        counts = r["counts"] or {}
        r["osm_pois"] = sum(counts.values())
        r["osm_cafe"] = counts.get("cafe", 0)
        r["counts"] = {**counts, "cafe": len(points)}
        r["competitors"] = {"cafe": [p["id"] for p in points]}
        r["revision"] = source + ":" + str(r["revision"])


@lru_cache(maxsize=1)
def business_index(path: str, mtime: int, size: int):
    by_ward: dict[str, Counter[str]] = defaultdict(Counter)
    coords = []
    sectors = []
    with closing(sqlite3.connect(path + "?mode=ro", uri=True)) as db:
        for code, sector, x, y in db.execute(
            "select ward,sector,lon,lat from records where lon is not null and lat is not null"
        ):
            by_ward[code][sector] += 1
            coords.append((x, y))
            sectors.append(sector)
    return by_ward, sh.STRtree(sh.points(coords)), sectors


def businesses():
    path = ready(DATA_DIR / "processed/outlets.sqlite")
    if not path.is_file():
        return None
    s = path.stat()
    return business_index(path.resolve().as_uri(), s.st_mtime_ns, s.st_size)


def apply_catchments(zones: list[Row], source: Source) -> None:
    if source == "osm":
        return
    coordinates = [(p["x"], p["y"]) for values in cafes(source).values() for p in values]
    if not coordinates:
        raise HTTPException(503, "Chưa đủ dữ liệu cạnh tranh.")
    tree = sh.STRtree(sh.points(coordinates))
    for zone in zones:
        if zone.get("counts") is not None:
            zone["counts"]["cafe"] = len(tree.query(shape(zone["geometry"]), predicate="covers"))


def within(geometry: Row, source: Source, category: str) -> Row:
    geom = shape(geometry)
    out: Row = {}
    index = businesses()
    if index:
        _, tree, sectors = index
        out["outlets"] = Counter(sectors[i] for i in tree.query(geom, predicate="covers"))
    if source != "osm":
        if category != "cafe":
            raise HTTPException(422, "Nguồn hợp nhất chỉ dùng cho cà phê.")
        sh.prepare(geom)
        out["cafes"] = sum(
            1 for group in cafes(source).values() for p in group if sh.intersects_xy(geom, p["x"], p["y"])
        )
    return out
