"""Build optional reference markers from the imported Hanoi directory and local OSM snapshot."""

import argparse
from pathlib import Path
from typing import Any

import psycopg
import shapely as sh

from pipelines.hanoi_localities import read_places, sample
from pipelines.load.common import DATA_DIR, connect
from pipelines.locality_roads import road_places

# Keep candidates on the same historic-clipped street and inside a single current ward.
# Distances are computed in the same local metric projection as the original lane export.
BASE = """
WITH segments AS MATERIALIZED (
    SELECT e.site_id,e.tier,e.ward_code,e.geom,
        CASE WHEN e.tier='R' AND GeometryType(e.geom)='LINESTRING'
             THEN ST_Scale(e.geom,103960,110720) END AS line
    FROM company_map_evidence e JOIN available_sites a USING(site_id)
    WHERE e.ward_code IS NOT NULL AND (
       (e.tier='N' AND e.method='number_reference' AND e.distance_m BETWEEN 0 AND 50)
       OR (e.tier='Z' AND e.method='locality')
       OR (e.tier='R' AND e.method IN ('street','alley')))
), points AS MATERIALIZED (
    SELECT site_id,CASE WHEN tier='R' THEN 'T' ELSE tier END AS tier,ward_code,
        CASE WHEN tier='R' THEN ST_SnapToGrid(ST_Scale(ST_LineInterpolatePoint(line,0.5),
                1.0/103960,1.0/110720),0.0000001) ELSE geom END AS pt,
        CASE WHEN tier='R' THEN geom END AS route
    FROM segments WHERE tier<>'R' OR (
        line IS NOT NULL AND ST_IsSimple(line) AND NOT ST_IsClosed(line)
        AND ST_Length(line) BETWEEN 5 AND 800)
)
INSERT INTO staged_refs(site_id,evidence_id,tier,ward_code,geom)
SELECT p.site_id,p.site_id,p.tier,p.ward_code,p.pt FROM points p JOIN available_wards w
ON w.geo_code=p.ward_code
WHERE ST_Contains(w.geom,p.pt) AND (p.route IS NULL OR ST_Covers(w.padded,p.route))
  AND NOT EXISTS (SELECT 1 FROM available_wards other
     WHERE other.geo_code<>w.geo_code AND ST_Intersects(other.geom,p.pt))
"""


def build(db: psycopg.Connection[Any], raw: Path, *, apply: bool = False) -> dict[str, int]:
    with db.transaction(), db.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('company_references'),12)")
        cur.execute("""CREATE TEMP TABLE available_wards ON COMMIT DROP AS
            SELECT geo_code,geom,ST_Buffer(geom,0.000001) AS padded FROM admin_units
            WHERE parent_code='01' AND geography_version='VN-2025' AND level='xa_phuong'""")
        cur.execute("CREATE INDEX ON available_wards USING gist(geom)")
        cur.execute("ANALYZE available_wards")
        cur.execute("SELECT geo_code,ST_AsBinary(geom) FROM available_wards")
        wards = {k: sh.from_wkb(bytes(g)) for k, g in cur.fetchall()}
        if not wards:
            raise ValueError("Missing Hanoi boundaries")
        cur.execute("""CREATE TEMP TABLE available_sites ON COMMIT DROP AS
            SELECT s.site_id,s.address,coalesce(nullif(s.registration_code,''),lower(s.name)) AS identity
            FROM company_locations s WHERE s.review='pending' AND btrim(s.address)<>''
              AND NOT EXISTS (SELECT 1 FROM company_locations v WHERE v.review='verified'
                AND v.registration_code=s.registration_code AND v.address_norm=s.address_norm AND v.address_norm<>'')
              AND NOT EXISTS (SELECT 1 FROM company_map_extension x WHERE x.site_id=s.site_id)
              AND NOT EXISTS (SELECT 1 FROM company_guides g WHERE g.site_id=s.site_id)
              AND NOT EXISTS (SELECT 1 FROM company_map_evidence e WHERE e.site_id=s.site_id
                AND e.tier IN ('A','B','C','I'))
            ORDER BY s.site_id FOR UPDATE OF s""")
        cur.execute("ANALYZE available_sites")
        cur.execute("CREATE TEMP TABLE staged_refs (LIKE company_references INCLUDING ALL) ON COMMIT DROP")
        cur.execute(BASE)
        cur.execute("""SELECT a.site_id,a.address,a.identity FROM available_sites a
            WHERE NOT EXISTS (SELECT 1 FROM staged_refs r WHERE r.site_id=a.site_id)
              AND NOT EXISTS (SELECT 1 FROM company_map_evidence e WHERE e.site_id=a.site_id)""")
        records = cur.fetchall()
        places = read_places(raw, wards, records)
        for key, point in road_places(cur, records).items():
            places.setdefault(key, point)
        for sid, code, clause, oid, label, x, y in sample(records, places):
            if code not in wards:
                continue
            cur.execute(
                """INSERT INTO staged_refs(site_id,tier,ward_code,clause,place_id,place_name,geom)
                VALUES (%s,%s,%s,%s,%s,%s,ST_SetSRID(ST_MakePoint(%s::float8,%s::float8),4326))""",
                (sid, "L" if oid else "D", code, clause, oid, label, x, y),
            )
        cur.execute("""SELECT 1 FROM staged_refs r WHERE tier='L' AND
            (SELECT count(*) FROM available_wards w WHERE ST_Intersects(w.geom,r.geom))<>1 LIMIT 1""")
        if cur.fetchone():
            raise ValueError("Ambiguous locality point")
        cur.execute("SELECT tier,count(*) FROM staged_refs GROUP BY tier")
        counts = dict(cur.fetchall())
        if not counts.get("T"):
            raise ValueError("Missing eligible routes. Load company map data first.")
        if apply:
            cur.execute("DELETE FROM company_references")
            cur.execute("INSERT INTO company_references SELECT * FROM staged_refs")
        cur.execute("DROP TABLE pg_temp.staged_refs, pg_temp.available_sites, pg_temp.available_wards")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    with connect() as conn:
        print(build(conn, DATA_DIR / "raw", apply=parser.parse_args().apply))
