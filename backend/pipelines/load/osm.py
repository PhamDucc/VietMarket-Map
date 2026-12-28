"""Ghi ranh giới và điểm OSM vào PostGIS."""

import datetime
from typing import Any

import psycopg

from pipelines.load.common import clear_source
from pipelines.transform.osm import PoiTuple


def load_boundaries(conn: psycopg.Connection, units: list[dict[str, Any]]) -> None:
    today = datetime.date.today().isoformat()
    if not units:
        raise ValueError("No boundaries to import")
    if conn.execute("SELECT 1 FROM admin_units WHERE geography_version='VN-2025' LIMIT 1").fetchone():
        raise ValueError("Use a separate database for OSM administrative boundaries")
    clear_source(conn, "demo")
    with conn.cursor() as cur:
        for u in units:
            cur.execute(
                """INSERT INTO admin_units (geo_code,name,level,geography_version,source_id,geom)
                   VALUES (%s,%s,'xa_phuong',%s,'osm_boundaries',
                           ST_Multi(ST_SetSRID(ST_GeomFromText(%s),4326)))
                   ON CONFLICT (geo_code) DO UPDATE SET name=EXCLUDED.name,
                     geography_version=EXCLUDED.geography_version, geom=EXCLUDED.geom""",
                (u["geo_code"], u["name"], f"OSM-{today}", u["geom"].wkt),
            )


def load_pois(
    conn: psycopg.Connection, pois: dict[str, PoiTuple], observed: datetime.date | None = None
) -> None:
    """`observed` là ngày của bản chụp OSM; bỏ trống khi vừa tải trực tiếp trong hôm nay."""
    if not pois:
        raise ValueError("Empty Overpass response. No POIs were changed.")
    day = observed or datetime.date.today()
    clear_source(conn, "demo")
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO pois (osm_id,name,category,geom,source_id,observed_at)
               VALUES (%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326),'osm_pois',%s)
               ON CONFLICT (osm_id) DO UPDATE SET
                 name=EXCLUDED.name, category=EXCLUDED.category,
                 geom=EXCLUDED.geom, observed_at=EXCLUDED.observed_at
               WHERE pois.source_id='osm_pois' AND NOT pois.verified""",
            [(k, v[0], v[1], v[2], v[3], day) for k, v in pois.items()],
        )
