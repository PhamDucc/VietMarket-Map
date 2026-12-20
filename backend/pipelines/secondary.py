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
