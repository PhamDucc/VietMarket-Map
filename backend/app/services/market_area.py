"""Shared coverage and population estimates for offline Hanoi services."""

import json
from typing import Any, Literal, get_args

from fastapi import HTTPException

from app.db.session import query, query_one

Category = Literal["cafe", "food", "retail", "finance", "education", "health", "office", "market", "transit"]
CATEGORIES = get_args(Category)
WARD_SQL = """SELECT a.geo_code,a.name,a.geom,p.value::float8 AS population
 FROM admin_units a LEFT JOIN indicator_values p ON p.geo_code=a.geo_code AND p.indicator_id='population'
 AND p.period='2025' AND p.source_id='hn_plan' AND p.geography_version=a.geography_version
 WHERE a.parent_code='01' AND a.level='xa_phuong' AND a.geography_version='VN-2025'"""


def check_center(lng: float, lat: float) -> None:
    if not query_one(
        f"""WITH wards AS ({WARD_SQL})
        SELECT 1 AS ok FROM wards WHERE ST_Covers(geom,ST_SetSRID(ST_Point(%s,%s),4326)) LIMIT 1""",
        (lng, lat),
    ):
        raise HTTPException(422, "Tâm nằm ngoài các xã, phường Hà Nội đã nạp.")


def metrics(zones: list[dict[str, Any]]) -> None:
    rows = query(
        f"""
        WITH zones AS (
          SELECT id, ST_SetSRID(ST_GeomFromGeoJSON(value::text),4326) AS geom
          FROM jsonb_array_elements(%s::jsonb) WITH ORDINALITY AS t(value,id)
        ), wards AS ({WARD_SQL}),
        pop AS (
          SELECT z.id, count(*) AS wards_touched, count(*) FILTER (WHERE w.population IS NULL) AS missing,
            sum(ST_Area(ST_Intersection(w.geom,z.geom)::geography)) AS covered_m2,
            sum(w.population*ST_Area(ST_Intersection(w.geom,z.geom)::geography)
                /NULLIF(ST_Area(w.geom::geography),0))::float8 AS residents
          FROM zones z JOIN wards w ON ST_Intersects(w.geom,z.geom) AND NOT ST_Touches(w.geom,z.geom)
          GROUP BY z.id
        )
        SELECT z.id, ST_Area(z.geom::geography)/1e6 AS area_km2,pop.wards_touched,pop.missing,pop.residents,
          pop.covered_m2 / NULLIF(ST_Area(z.geom::geography),0) AS coverage,
          EXISTS(SELECT 1 FROM pois WHERE source_id='osm_pois') AS available,
          (SELECT jsonb_object_agg(category,n) FROM (
              SELECT category,count(*) AS n FROM pois p
              WHERE p.source_id='osm_pois' AND ST_Covers(z.geom,p.geom) GROUP BY category
           ) AS totals) AS counts
        FROM zones z LEFT JOIN pop ON pop.id=z.id ORDER BY z.id
        """,
        (json.dumps([z["geometry"] for z in zones], allow_nan=False),),
    )
    for zone, stat in zip(zones, rows, strict=True):
        counts = stat["counts"] or {}
        zone.update(
            area_km2=round(stat["area_km2"], 4),
            wards_touched=stat["wards_touched"] or 0,
            area_coverage=round(stat["coverage"] or 0, 4),
            population_estimate=round(stat["residents"])
            if stat["residents"] is not None and not stat["missing"]
            else None,
            counts={k: counts.get(k, 0) for k in CATEGORIES} if stat["available"] else None,
        )
