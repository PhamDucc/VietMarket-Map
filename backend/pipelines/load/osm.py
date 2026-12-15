"""Ghi ranh giới và điểm OSM vào PostGIS."""

import datetime
import json
from typing import Any

import psycopg

from pipelines.load import brands as brand_load
from pipelines.transform.osm import PoiTuple


def load_boundaries(conn: psycopg.Connection, units: list[dict[str, Any]]) -> None:
    today = datetime.date.today().isoformat()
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
    conn: psycopg.Connection,
    pois: dict[str, PoiTuple],
    *,
    coverage_geom: dict[str, Any] | None = None,
    observed_dates: dict[str, str] | None = None,
    brand_records: dict[str, dict[str, Any]] | None = None,
) -> dict[str, int]:
    """Giữ ID, bằng chứng và brand; vắng trong lần tải không có nghĩa đã đóng."""
    if brand_records is not None and coverage_geom is None:
        raise ValueError("Nạp thương hiệu cần vùng tải rõ ràng.")
    counts = {"inserted": 0, "updated": 0, "protected": 0, "outside": 0}
    with conn.cursor() as cur:
        for key, value in pois.items():
            if coverage_geom:
                cur.execute(
                    "SELECT ST_Covers(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326),"
                    "ST_SetSRID(ST_MakePoint(%s,%s),4326))",
                    (json.dumps(coverage_geom), value[2], value[3]),
                )
                hit = cur.fetchone()
                if not hit or not hit[0]:
                    counts["outside"] += 1
                    continue
            cur.execute("SELECT source_id,verify_status FROM pois WHERE osm_id=%s FOR UPDATE", (key,))
            old = cur.fetchone()
            if old and (old[0] != "osm_pois" or old[1] != "unverified"):
                counts["protected"] += 1
                continue
            cur.execute(
                """INSERT INTO pois(osm_id,name,category,geom,source_id,observed_at)
                VALUES (%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326),'osm_pois',%s)
                ON CONFLICT(osm_id) DO UPDATE SET name=EXCLUDED.name,category=EXCLUDED.category,
                geom=EXCLUDED.geom,observed_at=COALESCE(EXCLUDED.observed_at,pois.observed_at)
                WHERE pois.source_id='osm_pois' AND pois.verify_status='unverified'""",
                (key, *value, (observed_dates or {}).get(key)),
            )
            counts["updated" if old else "inserted"] += cur.rowcount
    if brand_records is not None:
        assert coverage_geom is not None
        brand_counts = brand_load.load(conn, brand_records, coverage_geom)
        counts.update({f"brands_{key}": value for key, value in brand_counts.items()})
    return counts
