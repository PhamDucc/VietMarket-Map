"""Import documented, nearby POI links. Never match by proximity alone."""

import argparse
import csv
from pathlib import Path

import psycopg

from pipelines.load.common import connect


def link(conn: psycopg.Connection, path: Path) -> int:
    seen = set()
    with conn.transaction(), path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != ["site_id", "site_name", "osm_id", "poi_name", "evidence"]:
            raise ValueError("Check link header")
        for i, row in enumerate(rows, 2):
            sid = row["site_id"]
            if None in row or not (row["evidence"] or "").strip() or sid in seen:
                raise ValueError(f"Missing or duplicate evidence at line {i}")
            r = conn.execute(
                """UPDATE company_locations s SET poi_id=p.id,link_evidence=%s
                FROM pois p WHERE s.site_id=%s AND s.name=%s AND s.review='verified'
                AND p.osm_id=%s AND p.name=%s AND ST_DWithin(p.geom::geography,s.geom::geography,50)
                AND (s.poi_id IS NULL OR s.poi_id=p.id)""",
                (row["evidence"], sid, row["site_name"], row["osm_id"], row["poi_name"]),
            )
            if r.rowcount != 1:
                raise ValueError(f"Stale, distant or ambiguous link at line {i}")
            seen.add(sid)
    return len(seen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    with connect() as db:
        print("Documented POI links", link(db, args.file))
