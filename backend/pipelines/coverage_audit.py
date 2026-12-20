"""Produce aggregate QA files from the imported dataset without exposing registry identifiers."""

import argparse
import csv
import json
from pathlib import Path

import psycopg

from pipelines.load.common import connect


def export(conn: psycopg.Connection, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("""CREATE TEMP TABLE audit_wards ON COMMIT DROP AS
            SELECT geo_code,name,geom FROM admin_units WHERE level='xa_phuong' AND parent_code='01'
            AND geography_version='VN-2025'""")
        if cur.rowcount != 126:
            raise ValueError("Expected 126 Hanoi wards")
        cur.execute("""CREATE TEMP TABLE cuts ON COMMIT DROP AS
            SELECT a.geo_code,t.osm_id,t.highway,t.name,
            ST_Length(ST_CollectionExtract(ST_Intersection(t.geom,a.geom),2)::geography) AS m
            FROM audit_wards a JOIN road_segments t ON ST_Intersects(a.geom,t.geom)""")
        cur.execute("""WITH pieces AS (SELECT osm_id,sum(m) AS meters,count(*) AS uses FROM cuts GROUP BY osm_id),
            totals AS (SELECT osm_id,ST_Length(geom::geography) AS len FROM road_segments)
            SELECT count(*),sum(len),sum(meters),count(*) FILTER(WHERE uses>1),
            count(*) FILTER(WHERE meters IS NULL),count(*) FILTER(WHERE meters-len>0.2)
            FROM totals LEFT JOIN pieces USING(osm_id)""")
        road = cur.fetchone()
        if not road or not road[0] or road[2] is None or road[-1]:
            raise ValueError("Check road coverage and overlapping boundaries")
        audit = dict(
            zip(
                ["ways", "total_m", "allocated_m", "shared_ways", "outside_wards", "excess_over_20cm"],
                road,
                strict=True,
            )
        )
        audit["unallocated_m"] = road[1] - road[2]
        cur.execute("""WITH road AS (
           SELECT geo_code,count(*) AS ways,sum(m) AS metres,
             count(*) FILTER(WHERE name ILIKE 'ngõ %' OR name ILIKE 'ngách %') AS named_lanes
           FROM cuts GROUP BY geo_code),
        points AS (SELECT a.geo_code,count(*) AS n,count(*) FILTER(WHERE p.category='cafe') AS cafe,
            count(*) FILTER(WHERE p.category='education') AS education,
            count(*) FILTER(WHERE p.category='transit') AS transit,count(*) FILTER(WHERE p.category='office') AS office
            FROM audit_wards a JOIN pois p ON ST_Contains(a.geom,p.geom) GROUP BY a.geo_code),
        verified AS (SELECT ward_code,count(*) AS n FROM company_locations WHERE review='verified' GROUP BY ward_code),
        pending AS (SELECT c.ward_code,count(DISTINCT c.site_id) AS n FROM address_candidates c JOIN company_locations s USING(site_id)
          WHERE s.review='pending' AND c.provider='osm' AND NOT EXISTS (
           SELECT 1 FROM company_locations v WHERE v.review='verified' AND v.registration_code=s.registration_code
           AND v.address_norm=s.address_norm AND v.address_norm<>'') GROUP BY c.ward_code)
        SELECT a.geo_code,a.name,ST_Area(a.geom::geography)/1e6,iv.value,r.ways,r.metres,r.named_lanes,
         p.n,p.cafe,p.education,p.office,p.transit,coalesce(v.n,0),coalesce(c.n,0)
        FROM audit_wards a LEFT JOIN indicator_values iv ON iv.geo_code=a.geo_code AND iv.source_id='hn_plan'
         AND iv.indicator_id='population' AND iv.period='2025' AND iv.geography_version='VN-2025'
        LEFT JOIN road r ON a.geo_code=r.geo_code LEFT JOIN points p ON a.geo_code=p.geo_code
        LEFT JOIN verified v ON v.ward_code=a.geo_code LEFT JOIN pending c ON c.ward_code=a.geo_code ORDER BY 1""")
        records = cur.fetchall()
        if len(records) != 126 or not all(r[3] and r[4] and r[7] for r in records):
            raise ValueError("Missing residents, roads or POI observations")
        with (folder / "ma_tran_126.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    "ma_xa",
                    "ten",
                    "km2",
                    "dan_so_2025",
                    "so_doan",
                    "duong_m",
                    "ngo_co_ten",
                    "poi",
                    "cafe",
                    "giao_duc",
                    "van_phong",
                    "giao_thong",
                    "da_duyet",
                    "cho_duyet_osm",
                    "canh_bao",
                ]
            )
            for r in records:
                warnings = []
                if not r[8]:
                    warnings.append("thieu_quan_tren_osm")
                if not r[12]:
                    warnings.append("chua_co_dia_chi_duyet")
                if not r[6]:
                    warnings.append("chua_thay_ngo_co_ten")
                w.writerow([*r, "|".join(warnings) or "kiem_tra_do_phu"])
        cur.execute("""SELECT a.category,a.osm_id,b.osm_id,round(ST_Distance(a.geom::geography,b.geom::geography)::numeric,2)
          FROM pois a JOIN pois b ON a.id<b.id AND a.category=b.category AND lower(trim(a.name))=lower(trim(b.name))
            AND b.geom && ST_Expand(a.geom,0.00025) AND ST_DWithin(a.geom::geography,b.geom::geography,20)
          WHERE trim(a.name)<>'' ORDER BY 1,2,3""")
        with (folder / "poi_can_doi_chieu.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["category", "osm_a", "osm_b", "distance_m"])
            w.writerows(cur.fetchall())
        cur.execute("SELECT count(*) FROM pois")
        poi = cur.fetchone()
        assert poi
        audit["poi_outside_or_boundary"] = poi[0] - sum(r[7] for r in records)
        (folder / "kiem_tra_ranh.json").write_text(json.dumps(audit, indent=2), "utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        export(db, args.folder)
