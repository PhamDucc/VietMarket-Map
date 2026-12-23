"""Real PostGIS geometry, source precedence and atomic publication tests."""

import gzip
from pathlib import Path

import psycopg
import pytest
from psycopg.rows import dict_row

from app.api.v1.endpoints import references
from app.repositories import layers
from pipelines.companies import import_sites, records
from pipelines.company_references import build
from pipelines.locality_roads import road_places

pytestmark = pytest.mark.db


def test_rural_route_requires_unique_shared_endpoint(db_url):
    records = [("1", "Thôn A, Xã Sơn Đông, Thị xã Sơn Tây, Hà Nội", "company")]
    with psycopg.connect(db_url) as db, db.transaction(force_rollback=True), db.cursor() as cur:
        cur.execute(
            "CREATE TEMP TABLE available_wards AS SELECT '09616' AS geo_code, ST_MakeEnvelope(105,20,106,21,4326) AS geom"
        )
        cur.execute(
            "CREATE TEMP TABLE road_segments(osm_id bigint,geom geometry,name text,highway text,source_id text)"
        )

        def add(key, name, kind, wkt):
            cur.execute(
                "INSERT INTO pg_temp.road_segments VALUES (%s,ST_GeomFromText(%s,4326),%s,%s,'osm_roads')",
                (key, wkt, name, kind),
            )

        add(1, "Sơn Đông", "residential", "LINESTRING(105.5 20.2,105.51 20.2)")
        add(2, "Quốc lộ 21", "trunk", "LINESTRING(105.5 20.1,105.5 20.3)")
        assert not road_places(cur, records)
        add(3, "Quốc lộ 21", "trunk", "LINESTRING(105.51 20.1,105.51 20.2)")
        places = road_places(cur, records)
        assert places["09616", "sơn đông"][-2:] == (105.51, 20.2)
        add(4, "Quốc lộ 21", "trunk", "LINESTRING(105.5 20.1,105.5 20.2)")
        assert not road_places(cur, records)


def test_unknown_ward_does_not_duplicate_the_city_total(db_url, monkeypatch):
    # Simulate a legacy directory view, without weakening the current NOT NULL checks.
    monkeypatch.setattr(
        references,
        "DIRECTORY",
        """SELECT 'legacy' AS site_id, NULL::text AS ward_code, 'V' AS tier,
           'verified' AS review, false AS shadowed, ST_SetSRID(ST_MakePoint(105.78,21.02),4326) AS point_geom""",
    )
    with psycopg.connect(db_url, row_factory=dict_row) as db:
        monkeypatch.setattr(references, "query_one", lambda sql, params: db.execute(sql, params).fetchone())
        data = references.coverage()["summary"]
        assert data["address_sites"] == 1 and data["point_wards"] == 0
        assert "city_total" not in data


def test_landmark_lifecycle(db_url, tmp_path: Path, monkeypatch):
    registry = tmp_path / "company.csv"
    registry.write_text(
        "site_id,ten,dia_chi,ma_so\n" + "".join(f"{n},Công ty {n},Phố thử {n},\n" for n in range(1, 11)),
        "utf8",
    )
    with gzip.open(tmp_path / "hanoi_landmarks.jsonl.gz", "wb"):
        pass
    with psycopg.connect(db_url) as db, db.transaction(force_rollback=True):

        def query(sql, params):
            with db.cursor(row_factory=dict_row) as cur:
                return cur.execute(sql, params).fetchone()

        monkeypatch.setattr(references, "query_one", query)
        monkeypatch.setattr(layers, "query_one", query)
        db.execute(
            "UPDATE admin_units SET parent_code='01',geography_version='VN-2025' WHERE geo_code IN ('TEST-A','TEST-B')"
        )
        import_sites(db, records(registry))

        def insert(n, wkt, tier="R", method="street", distance=None):
            db.execute(
                """INSERT INTO company_map_evidence(site_id,tier,method,reason,label,attribution,osm_ids,ward_code,geom,distance_m)
                VALUES(%s,%s,%s,'reason','Ngõ Mẫu','OSM',ARRAY['way/1'],'TEST-A',ST_GeomFromText(%s,4326),%s)""",
                (str(n), tier, method, wkt, distance),
            )

        insert(1, "LINESTRING(105.781 21.025,105.783 21.025,105.783 21.027)")
        insert(2, "LINESTRING(105.7801 21.021,105.7899 21.021)")
        insert(3, "LINESTRING(105.785 21.021,105.785 21.023,105.786 21.023,105.785 21.021)")
        insert(4, "MULTILINESTRING((105.783 21.022,105.784 21.022),(105.785 21.022,105.786 21.022))")
        insert(5, "LINESTRING(105.789 21.021,105.791 21.021)")
        insert(6, "POINT(105.785 21.022)", "Z", "locality")
        insert(7, "POINT(105.78500000000001 21.022)", "N", "number_reference", 38)
        insert(8, "POINT(105.785 21.022)", "N", "number_reference", 60)
        insert(9, "POINT(105.785 21.023)", "C", "local_number")
        expected = {"T": 1, "Z": 1, "N": 1}
        assert build(db, tmp_path) == expected
        assert references.references(limit=1, offset=0)["total"] == 0
        for _ in range(2):
            assert build(db, tmp_path, apply=True) == expected
        page = references.references(q="ngo mau", ward="TEST-A", limit=2, offset=0)
        assert page["total"] == 3 and page["has_more"]
        assert references.references(ward="TEST-B", limit=1, offset=0)["total"] == 0
        feature = references.references(tier=["T"], limit=1, offset=0)["features"][0]
        assert feature["properties"]["route"]["type"] == "LineString"
        assert feature["geometry"]["coordinates"][0] == 105.783
        assert not feature["properties"]["is_address"] and not feature["properties"]["verified"]
        assert references.references(bbox="105.7801,21.0201,105.784,21.028", limit=5, offset=0)["total"] == 1
        data = references.coverage()["summary"]
        assert data["point_sites"] == 4 and data["positions"] == 3
        assert data["address_sites"] == 1 and data["reference_sites"] == 3
        db.execute(
            "INSERT INTO company_references(site_id,tier,clause,ward_code) VALUES ('10','D',62,'TEST-B')"
        )
        area = references.coverage()["wards"][1]
        assert area["sample_sites"] == 1 and area["point_sites"] == 0
        assert area["area_label"] and "geom" not in area["samples"][0]
        # An empty normalized address alone is never evidence of a duplicate.
        db.execute("UPDATE company_locations SET address_norm='', registration_code='101' WHERE site_id='8'")
        db.execute(
            """INSERT INTO company_locations(site_id,registration_code,name,address,address_norm,source,
               review,ward_code,evidence,geom) VALUES ('reviewed','101','Other','...','','test','verified',
               'TEST-A','test',ST_SetSRID(ST_MakePoint(105.783,21.025),4326))"""
        )
        db.execute("DELETE FROM company_map_evidence WHERE site_id='8'")
        insert(8, "POINT(105.785 21.024)", "Z", "locality")
        assert build(db, tmp_path)["Z"] == 2
        db.execute("UPDATE company_locations SET name='new name' WHERE site_id='1'")
        with pytest.raises(ValueError, match="eligible"):
            build(db, tmp_path, apply=True)
        assert references.coverage()["summary"]["reference_sites"] == 2
        db.execute("DELETE FROM company_map_evidence WHERE site_id='7'")
        assert references.coverage()["summary"]["reference_sites"] == 1
