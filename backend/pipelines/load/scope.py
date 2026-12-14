"""Phạm vi phân tích theo mã phường; vùng tải có đệm đo bằng mét trên geography."""

import json
from typing import Any

import psycopg


def ward_scope(
    conn: psycopg.Connection, code: str, bbox: tuple[float, float, float, float] | None = None
) -> dict[str, Any]:
    if not code.isdigit() or len(code) != 5:
        raise ValueError("Cần mã phường chính thức gồm 5 chữ số.")
    row = conn.execute(
        """WITH w AS (
        SELECT geo_code,name,geography_version,geom FROM admin_units
        WHERE geo_code=%s AND level='xa_phuong' AND source_id<>'demo' FOR SHARE
        ), b AS (SELECT *, ST_Buffer(geom::geography,800)::geometry fetch_area FROM w)
        SELECT geo_code,name,geography_version,ST_AsGeoJSON(geom),ST_AsGeoJSON(fetch_area),
               ST_YMin(fetch_area),ST_XMin(fetch_area),ST_YMax(fetch_area),ST_XMax(fetch_area) FROM b""",
        (code,),
    ).fetchone()
    if not row:
        raise ValueError(f"Chưa có ranh giới phường {code}; chạy pipeline admin trước.")
    requested = bbox or tuple(row[5:9])
    south, west, north, east = requested
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        raise ValueError("BBOX phải theo south,west,north,east và có diện tích dương.")
    coverage = conn.execute(
        """WITH g AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s),4326) fetch_area),
        b AS (SELECT ST_MakeEnvelope(%s,%s,%s,%s,4326) geom)
        SELECT ST_AsGeoJSON(ST_Multi(ST_CollectionExtract(ST_Intersection(g.fetch_area,b.geom),3))),
               ST_Covers(b.geom,g.fetch_area),ST_Intersects(b.geom,g.fetch_area) FROM g,b""",
        (row[4], west, south, east, north),
    ).fetchone()
    if not coverage or not coverage[2] or not json.loads(coverage[0])["coordinates"]:
        raise ValueError("BBOX không giao vùng đệm của phường.")
    return {
        "ward_code": code,
        "name": row[1],
        "geography_version": row[2],
        "analysis_geom": json.loads(row[3]),
        "fetch_geom": json.loads(row[4]),
        "coverage_geom": json.loads(coverage[0]),
        "download_bbox_south_west_north_east": requested,
        "buffer_m": 800,
        "status": "complete" if coverage[1] else "partial",
    }


def record_coverage(
    conn: psycopg.Connection,
    scope: dict[str, Any],
    *,
    source: str,
    layer: str,
    period: str,
    batch: str,
    metadata: dict[str, Any],
    offline: bool = False,
) -> None:
    conn.execute(
        """INSERT INTO data_coverage(source_id,layer,period,batch_id,status,geom,metadata)
        VALUES (%s,%s,%s,%s,%s,ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)),%s::jsonb)
        ON CONFLICT(source_id,layer,period,batch_id) DO NOTHING""",
        (
            source,
            layer,
            period,
            batch,
            "partial" if offline else scope["status"],
            json.dumps(scope["coverage_geom"]),
            json.dumps({**scope, **metadata}, ensure_ascii=False),
        ),
    )
