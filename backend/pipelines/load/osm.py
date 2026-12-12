"""Ghi ranh giới và điểm OSM vào PostGIS."""

import datetime
from typing import Any

import psycopg

from pipelines.load.common import clear_source
from pipelines.transform.osm import PoiTuple


def load_boundaries(conn: psycopg.Connection, units: list[dict[str, Any]]) -> None:
    today = datetime.date.today().isoformat()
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
        cur.execute(
            "DELETE FROM admin_units WHERE source_id='osm_boundaries' AND NOT (geo_code = ANY(%s))",
            ([u["geo_code"] for u in units],),
        )
    conn.commit()


def load_pois(conn: psycopg.Connection, pois: dict[str, PoiTuple]) -> None:
    clear_source(conn, "demo")
    with conn.cursor() as cur:
        cur.execute("DELETE FROM pois WHERE source_id='osm_pois'")
        cur.executemany(
            """INSERT INTO pois (osm_id,name,category,geom,source_id,observed_at)
               VALUES (%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326),'osm_pois',CURRENT_DATE)
               ON CONFLICT (osm_id) DO NOTHING""",
            [(k, v[0], v[1], v[2], v[3]) for k, v in pois.items()],
        )
    conn.commit()
