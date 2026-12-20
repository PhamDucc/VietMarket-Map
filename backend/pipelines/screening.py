"""Calculate and review raw counts and walkable kilometres before comparing wards."""

import argparse
import csv
from datetime import date
from pathlib import Path

import psycopg

from pipelines.load.common import connect

FIELDS = ["geo_code", "metric", "measured", "collected_on", "source", "evidence"]
# Repeated OSM imports are unique by osm_id. Reviewers resolve duplicate physical venues before sign-off.
METRICS = {
    "business": """SELECT count(DISTINCT s.site_id) FROM company_locations s
        WHERE s.ward_code=a.geo_code AND s.review='verified' AND ST_Contains(a.geom,s.geom)
        AND lower(trim(s.status)) IN ('đang hoạt động','active','đang hoạt động (đã được cấp gcn đkt)')""",
    "access": """SELECT coalesce(sum(ST_Length(ST_CollectionExtract(ST_Intersection(t.geom,a.geom),2)::geography)),0)/1000
        FROM road_segments t WHERE ST_Intersects(t.geom,a.geom)
        AND t.highway IN ('footway','pedestrian','living_street','residential','path','steps','service','unclassified','tertiary')
        AND COALESCE(t.access,'yes') IN ('yes','public','permissive','designated')
        AND COALESCE(t.foot,'yes') IN ('yes','permissive','designated')
        AND COALESCE(t.service,'') NOT IN ('driveway','parking_aisle')""",
    "anchors": """SELECT count(*) FROM pois p WHERE ST_Contains(a.geom,p.geom)
        AND p.category IN ('education','market','transit')
        AND NOT EXISTS(SELECT 1 FROM company_locations s WHERE s.poi_id=p.id AND s.review='verified')""",
    "competition": """SELECT count(*) FROM pois p WHERE p.category='cafe' AND ST_Contains(a.geom,p.geom)""",
}


def observations(conn: psycopg.Connection) -> dict[tuple[str, str], float]:
    fields = ",".join(f"({expr})" for expr in METRICS.values())
    rows = conn.execute(f"""SELECT a.geo_code,{fields} FROM admin_units a
        WHERE a.parent_code='01' AND a.level='xa_phuong' AND a.geography_version='VN-2025'
        ORDER BY a.geo_code""")
    return {
        (code, metric): round(float(value), 6)
        for code, *values in rows
        for metric, value in zip(METRICS, values, strict=True)
    }


def publish(conn: psycopg.Connection, study: str, path: Path, values: dict[tuple[str, str], float]) -> int:
    if (
        not study.strip()
        or len(study) > 80
        or conn.execute("SELECT 1 FROM market_measurements WHERE study=%s", (study,)).fetchone()
    ):
        raise ValueError("Supply a new study identifier")
    approved = []
    dates: dict[str, date] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected review columns")
        for line, row in enumerate(reader, 2):
            if not row["evidence"] or not row["evidence"].strip():
                continue
            code, metric = row["geo_code"], row["metric"]
            value = values.get((code, metric))
            day = date.fromisoformat(row["collected_on"])
            if (
                value is None
                or not row["source"].strip()
                or day > date.today()
                or float(row["measured"]) != value
                or dates.setdefault(metric, day) != day
            ):
                raise ValueError(f"Check observation at line {line}")
            approved.append((study, code, metric, value, day, row["source"], row["evidence"]))
    if not approved:
        raise ValueError("No reviewed measurements")
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO market_measurements
            (study,geo_code,metric,measured,collected_on,source,evidence)
            VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            approved,
        )
    return len(approved)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--export", type=Path)
    group.add_argument("--approved", type=Path)
    parser.add_argument("--study")
    args = parser.parse_args()
    with connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        values = observations(conn)
        if args.export:
            with args.export.open("x", encoding="utf-8-sig", newline="") as stream:
                out = csv.writer(stream)
                out.writerow(FIELDS)
                for (code, metric), v in values.items():
                    out.writerow([code, metric, v, "", "", ""])
            print("Measurements pending review:", len(values))
        elif args.study:
            print("Measurements accepted:", publish(conn, args.study, args.approved, values))
        else:
            parser.error("Use --study with --approved")


if __name__ == "__main__":
    main()
