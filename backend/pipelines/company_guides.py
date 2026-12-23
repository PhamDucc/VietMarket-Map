"""Validate and atomically replace the optional Hanoi navigation layers."""

import argparse
import gzip
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import psycopg
import shapely as sh

from pipelines.companies import normalize
from pipelines.load.common import connect

METHODS = {
    "F": {"lane_representative"},
    "G": {"lane_entrance"},
    "Q": {"partial_building", "alley_number", "alley_interpolation", "alley_mouth_estimate"},
}


def finite(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def valid_ids(ids: Any, pattern: str) -> bool:
    return (
        isinstance(ids, list)
        and bool(ids)
        and all(isinstance(s, str) and re.fullmatch(pattern, s) for s in ids)
        and len(set(ids)) == len(ids)
    )


def checked(r: dict[str, Any]) -> tuple[Any, ...]:
    tier, method = r["tier"], r["method"]
    ways, ids = r["way_ids"], r["osm_ids"]
    span = r["span_m"]
    if (
        method not in METHODS.get(tier, set())
        or not isinstance(r.get("ma_so"), str)
        or r["verified"] is not False
        or r["is_address"] is not False
        or not all(
            isinstance(r[k], str) and r[k].strip()
            for k in ["label", "site_id", "ten", "dia_chi", "ward_code", "attribution"]
        )
        or type(r["recovered"]) is not bool
        or type(r["footprints"]) is not int
        or r["footprints"] < 0
        or not all(finite(r[k]) for k in ["length_m", "lon", "lat"])
        or not valid_ids(ways, r"way/[1-9]\d*")
        or not valid_ids(ids, r"(?:node|way)/[1-9]\d*")
    ):
        raise ValueError("Invalid navigation properties")
    if method in ("alley_interpolation", "alley_mouth_estimate"):
        if (
            len(ids) != 2
            or not finite(span)
            or not 3 <= span <= (100 if method == "alley_mouth_estimate" else 150)
        ):
            raise ValueError("Invalid navigation span")
    elif span is not None or (tier != "F" and len(ids) != 1):
        raise ValueError("Unexpected guide evidence")
    route = sh.from_wkt(r["route"])
    pt = sh.Point(r["lon"], r["lat"])
    if (
        route.geom_type not in ("LineString", "MultiLineString")
        or route.is_empty
        or not route.is_valid
        or sh.get_coordinate_dimension(route) != 2
        or not sh.box(105, 20, 107, 22).covers(route)
    ):
        raise ValueError("Invalid route")
    line = sh.affinity.scale(route, xfact=103960, yfact=110720, origin=(0, 0))
    point = sh.affinity.scale(pt, xfact=103960, yfact=110720, origin=(0, 0))
    if (
        abs(line.length - r["length_m"]) > 0.02
        or not 5 <= r["length_m"] <= 6000
        or point.distance(line) > (25 if tier == "Q" else 0.1)
    ):
        raise ValueError("Guide does not match route")
    if tier == "F" and (
        r["recovered"]
        or line.geom_type != "LineString"
        or not line.is_simple
        or line.is_closed
        or line.length > 100
        or set(ids) != set(ways)
        or point.distance(line.interpolate(0.5, normalized=True)) > 0.05
    ):
        raise ValueError("Invalid lane midpoint")
    if tier == "G" and (
        not ids[0].startswith("way/")
        or ids[0] in ways
        or line.boundary.is_empty
        or point.distance(line.boundary) > 1.1
    ):
        raise ValueError("Invalid parent junction")
    return (
        r["site_id"],
        normalize(r["ten"]),
        normalize(r["dia_chi"]).casefold(),
        normalize(r["ma_so"]).replace("-", ""),
        tier,
        method,
        r["label"],
        r["ward_code"],
        "SRID=4326;" + pt.wkt,
        "SRID=4326;" + route.wkt,
        r["recovered"],
        r["length_m"],
        span,
        r["footprints"],
        ids,
        ways,
        r["attribution"],
    )


def load(conn: psycopg.Connection[Any], path: Path, *, apply: bool = False) -> dict[str, int]:
    counts: Counter[str] = Counter()
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('company_guides'), 11)")
        cur.execute("""CREATE TEMP TABLE staged_guides(
          site_id text,name text,addr text,reg text,tier text,method text,label text,ward_code text,
          geom geometry(Point,4326),route geometry(Geometry,4326),recovered boolean,length_m float8,
          span_m float8,footprints integer,osm_ids text[],way_ids text[],attribution text,
          PRIMARY KEY(site_id,tier)) ON COMMIT DROP""")
        with (
            gzip.open(path, "rt", encoding="utf8") as source,
            cur.copy("COPY staged_guides FROM STDIN") as cp,
        ):
            for line in source:
                record = checked(json.loads(line))
                cp.write_row(record)
                counts[record[4]] += 1
        if not counts["G"]:
            raise ValueError("Missing entrance layer")
        cur.execute("""SELECT s.site_id FROM company_locations s JOIN staged_guides g USING(site_id)
            WHERE s.review='pending' AND s.name=g.name AND s.address_norm=g.addr
             AND coalesce(s.registration_code,'')=g.reg ORDER BY s.site_id FOR UPDATE OF s""")
        if cur.rowcount != counts.total():
            raise ValueError("Stale directory or reviewed address")
        cur.execute("""WITH wards AS MATERIALIZED (
            SELECT geo_code,geom,ST_Buffer(geom,0.000001) AS padded FROM admin_units
            WHERE level='xa_phuong' AND parent_code='01' AND geography_version='VN-2025')
            SELECT g.site_id FROM staged_guides g LEFT JOIN wards w ON w.geo_code=g.ward_code
            WHERE w.geom IS NULL OR NOT ST_Covers(w.geom,g.geom) OR NOT ST_Covers(w.padded,g.route)
             OR (g.tier<>'G' AND NOT ST_Contains(w.geom,g.geom))
             OR (g.tier='F' AND NOT EXISTS (SELECT 1 FROM staged_guides j WHERE j.site_id=g.site_id
                AND j.tier='G' AND NOT j.recovered AND j.label=g.label AND j.ward_code=g.ward_code
                AND j.way_ids @> g.way_ids AND g.way_ids @> j.way_ids
                AND ST_Equals(j.route,g.route))) LIMIT 1""")
        if cur.fetchone():
            raise ValueError("Unpaired guide or inconsistent boundary")
        if apply:
            cur.execute("DELETE FROM company_guides")
            cur.execute("""INSERT INTO company_guides(site_id,tier,method,label,ward_code,geom,route,
              recovered,length_m,span_m,footprints,osm_ids,way_ids,attribution)
              SELECT site_id,tier,method,label,ward_code,geom,route,recovered,length_m,span_m,footprints,
              osm_ids,way_ids,attribution FROM staged_guides""")
        cur.execute("DROP TABLE pg_temp.staged_guides")
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with connect() as db:
        print(load(db, args.file, apply=args.apply))
