"""Nạp thử trong schema cô lập; kiểm tra không mất chỉ tiêu hoặc đếm trùng cấp."""

import json

import pytest
from psycopg.rows import dict_row

from pipelines.load.admin_boundaries import load
from pipelines.transform.admin_boundaries import transform
from tests.fixtures.admin_sample import admin_sample
from tests.integration import test_migrations

pytestmark = pytest.mark.db
MANIFEST = {"accessed_at": "2026-12-15", "note": "DỮ LIỆU TỔNG HỢP ĐỂ TEST"}
admin_db = test_migrations.migration_db


@pytest.fixture
def migration_db(admin_db):
    return admin_db


def prepare(migration_db):
    conn, migration = migration_db
    migration.upgrade()
    conn.execute("DELETE FROM pois")
    conn.execute("DELETE FROM admin_units")
    rows, _ = transform(*admin_sample())
    return conn, rows


def legacy(conn, rows):
    row = next(r for r in rows if r["geo_code"] == "00166")
    conn.execute(
        """INSERT INTO admin_units(geo_code,name,geom) VALUES
        ('OSM-R19335053','Cũ',ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)))""",
        (json.dumps(row["geom"]),),
    )
    conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,value,source_id)
        VALUES ('population','OSM-R19335053','2025',123,'test')""")


def test_dry_run_remap_idempotent_and_no_data_loss(migration_db):
    conn, rows = prepare(migration_db)
    legacy(conn, rows)
    report = load(conn, rows, MANIFEST)
    assert report["remapped"] == [{"old": "OSM-R19335053", "new": "00166"}]
    assert conn.execute("SELECT geo_code FROM admin_units").fetchall() == [("OSM-R19335053",)]
    assert not conn.execute("SELECT 1 FROM sources WHERE source_id LIKE 'admin_osm%'").fetchall()
    load(conn, rows, MANIFEST, apply=True)
    load(conn, rows, MANIFEST, apply=True)
    assert conn.execute("SELECT count(*) FROM admin_units").fetchone()[0] == 36
    assert conn.execute("SELECT geo_code,value FROM indicator_values").fetchall() == [("00166", 123)]
    assert conn.execute("SELECT count(*) FROM geo_entities").fetchone()[0] == 36


def test_conflicting_indicator_rolls_back_whole_import(migration_db):
    conn, rows = prepare(migration_db)
    legacy(conn, rows)
    conn.execute("""INSERT INTO admin_units(geo_code,name,geom)
        SELECT '00166','Mới',geom FROM admin_units WHERE geo_code='OSM-R19335053'""")
    conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,value,source_id)
        VALUES ('population','00166','2025',456,'test')""")
    with pytest.raises(ValueError, match="Trùng chỉ tiêu"):
        load(conn, rows, MANIFEST, apply=True)
    assert conn.execute("SELECT count(*) FROM admin_units").fetchone()[0] == 2
    assert conn.execute("SELECT sum(value) FROM indicator_values").fetchone()[0] == 579


@pytest.mark.parametrize("target", ["admin_units", "geo_entities"])
def test_unknown_cascade_reference_blocks_remap(migration_db, target):
    conn, rows = prepare(migration_db)
    legacy(conn, rows)
    conn.execute(f"CREATE TABLE project_ref(code text REFERENCES {target} ON DELETE CASCADE)")
    conn.execute("INSERT INTO project_ref VALUES ('OSM-R19335053')")
    with pytest.raises(ValueError, match="tham chiếu"):
        load(conn, rows, MANIFEST, apply=True)
    assert conn.execute("SELECT count(*) FROM project_ref").fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM admin_units").fetchone()[0] == 1


def test_api_tree_coverage_and_polygon_single_level(migration_db, client, monkeypatch):
    from app.repositories import regions, stats

    conn, rows = prepare(migration_db)
    load(conn, rows, MANIFEST, apply=True)
    conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,value,source_id)
        VALUES ('population','00166','2025',123,'test'),
               ('population','01','2025',10000000,'test'),
               ('population','VN','2025',100000000,'test')""")

    def query(statement, params=None):
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(statement, params)
            return cur.fetchall()

    monkeypatch.setattr(regions, "query", query)
    monkeypatch.setattr(regions, "query_one", lambda s, p=None: next(iter(query(s, p)), None))
    monkeypatch.setattr(stats, "query_one", lambda s, p=None: next(iter(query(s, p)), None))
    fc = client.get("/api/v1/regions", params={"level": "tinh", "parent": "VN"}).json()
    assert len(fc["features"]) == 34
    fc = client.get("/api/v1/regions", params={"level": "xa_phuong", "parent": "01"}).json()
    assert [f["properties"]["geo_code"] for f in fc["features"]] == ["00166"]
    profile = client.get("/api/v1/regions/01/profile").json()
    assert profile["poi_coverage_status"] == "unknown" and profile["cafe_density"] is None
    assert any("độ phủ" in n for n in profile["notes"])
    ward = next(r for r in rows if r["geo_code"] == "00166")
    result = stats.population_in_polygon(json.dumps(ward["geom"]))
    assert result["n_wards"] == 1 and result["pop_est"] == pytest.approx(123)
    conn.execute("""INSERT INTO data_coverage(source_id,layer,period,batch_id,status,geom)
        SELECT 'test','pois','2025','test-complete','complete',geom
        FROM admin_units WHERE geo_code='00166'""")
    profile = client.get("/api/v1/regions/00166/profile").json()
    assert profile["poi_coverage_status"] == "complete" and profile["cafe_density"] == 0
    assert client.get("/api/v1/regions/01/profile").json()["poi_coverage_status"] == "partial"
