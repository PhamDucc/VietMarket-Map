"""Publish a repeatable, explicitly indirect screening scenario from the Hanoi extract."""

import argparse
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

import psycopg

from pipelines.load.common import RAW_DIR, connect
from pipelines.screening import observations

SOURCE = "OSM-Hanoi-proxy-v1"
NOTE = "Secondary observations only. No customer responses or verified operating sites."


def poi_counts(conn: psycopg.Connection) -> dict[tuple[str, str], float]:
    """Group nearby like-named venues within each ward, retaining separate transit stops."""
    rows = conn.execute("""WITH local AS (
        SELECT a.geo_code,p.category,
          CASE WHEN p.category='transit' OR coalesce(btrim(p.name),'')=''
              THEN 'id:'||p.id::text ELSE 'name:'||lower(btrim(p.name)) END AS label,
          ST_Transform(p.geom,32648) AS geom
        FROM admin_units a JOIN pois p ON ST_Contains(a.geom,p.geom)
        WHERE a.parent_code='01' AND a.level='xa_phuong' AND a.geography_version='VN-2025'
        AND p.category IN ('cafe','transit','market','education')),
      places AS (SELECT DISTINCT geo_code,category,label,
        ST_ClusterDBSCAN(geom,eps:=20,minpoints:=1) OVER(PARTITION BY geo_code,category,label) AS cluster FROM local)
      SELECT geo_code,CASE WHEN category='cafe' THEN 'competition' ELSE 'anchors' END,count(*) FROM places GROUP BY 1,2""")
    return {(code, key): float(n) for code, key, n in rows}


def snapshot(conn: psycopg.Connection, manifest: dict[str, Any]) -> tuple[str, int]:
    day = datetime.fromisoformat(manifest["snapshot"]).date()
    if day > date.today():
        raise ValueError("Future snapshot")
    study = "secondary-" + day.isoformat()
    counts = manifest["counts"]
    with conn.transaction():
        row = conn.execute("""SELECT (SELECT count(*) FROM road_segments WHERE source_id='osm_roads'),
             (SELECT count(*) FROM pois WHERE source_id='osm_pois'),
             (SELECT count(*) FROM pois WHERE source_id<>'osm_pois'),
             (SELECT count(*) FROM road_segments WHERE source_id<>'osm_roads')""").fetchone()
        if row != (counts["roads"], counts["pois"], 0, 0) or min(counts["roads"], counts["pois"]) <= 0:
            raise ValueError("Load the matching Hanoi OSM snapshot in a separate dataset first")
        values = observations(conn)
        # This scenario has zero business weight, so include POIs even when linked to a business.
        grouped = poi_counts(conn)
        for pair in values:
            if pair[1] in {"competition", "anchors"}:
                values[pair] = grouped.get(pair, 0.0)
        if len(values) != 126 * 4:
            raise ValueError("Expected all Hanoi wards")
        entries = [
            (study, code, metric, v, day, SOURCE, NOTE)
            for (code, metric), v in values.items()
            if metric != "business" and v > 0
        ]
        if not entries:
            raise ValueError("No observations")
        if conn.execute(
            "SELECT 1 FROM market_measurements WHERE study=%s AND source<>%s", (study, SOURCE)
        ).fetchone():
            raise ValueError("A different study already uses this identifier")
        conn.execute("DELETE FROM market_measurements WHERE study=%s AND source=%s", (study, SOURCE))
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO market_measurements(study,geo_code,metric,measured,collected_on,source,evidence)
                VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                entries,
            )
    return study, len(entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=RAW_DIR / "hanoi_osm.json")
    args = parser.parse_args()
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        print("Secondary study", *snapshot(db, json.loads(args.manifest.read_text("utf8"))))
