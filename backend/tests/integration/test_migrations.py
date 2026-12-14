"""Kiểm tra chuyển schema trên dữ liệu tổng hợp, trong schema riêng của DB test."""

import importlib.util
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from alembic import op
from psycopg import sql

pytestmark = pytest.mark.db
VERSIONS = Path(__file__).resolve().parents[2] / "alembic" / "versions"


def load_migration(name):
    spec = importlib.util.spec_from_file_location(name, VERSIONS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def migration_db(db_url, monkeypatch):
    # db_url chỉ có khi cấu hình TEST_DATABASE_URL; transaction rollback cả schema sau test.
    with psycopg.connect(db_url) as conn:
        schema = f"migration_{uuid4().hex}"
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        conn.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(sql.Identifier(schema)))
        monkeypatch.setattr(op, "execute", conn.execute)
        initial = load_migration("0001_initial")
        migration = load_migration("0002_spatial_market")
        initial.upgrade()
        conn.execute("INSERT INTO sources(source_id,name) VALUES ('test','Dữ liệu tổng hợp')")
        conn.execute("""INSERT INTO admin_units(geo_code,name,geom) VALUES
            ('00166','Phường tổng hợp',ST_Multi(ST_GeomFromText(
            'POLYGON((105 21,105.01 21,105.01 21.01,105 21.01,105 21))',4326)))""")
        conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,value,source_id)
            VALUES ('population','00166','2025',123,'test')""")
        conn.execute("""INSERT INTO pois(osm_id,category,geom,source_id,verified)
            VALUES ('legacy','cafe',ST_SetSRID(ST_MakePoint(105.005,21.005),4326),'test',true)""")
        yield conn, migration
        conn.rollback()


def insert_grid(conn, cell="GRID:00166:v1:0:0", parent="00166"):
    conn.execute(
        """INSERT INTO grid_cell(cell_id,geo_code,grid_version,row_index,col_index,
        geom,representative_point) SELECT %s,%s,'v1',0,0,geom,
        ST_PointOnSurface(geom) FROM admin_units WHERE geo_code='00166'""",
        (cell, parent),
    )


def test_upgrade_downgrade_preserves_legacy_data(migration_db):
    conn, migration = migration_db
    migration.upgrade()
    assert conn.execute("SELECT value FROM indicator_values").fetchone()[0] == 123
    assert conn.execute("SELECT verified,verify_status,legacy_verified FROM pois").fetchone() == (
        False,
        "unverified",
        True,
    )
    insert_grid(conn)
    conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,value,source_id)
        VALUES ('q_raw','GRID:00166:v1:0:0','2025',50,'test')""")
    migration.downgrade()
    assert conn.execute("SELECT indicator_id,value FROM indicator_values").fetchall() == [("population", 123)]
    assert conn.execute("SELECT verified FROM pois").fetchone()[0] is True
    assert conn.execute("SELECT n_cafe,n_verified FROM area_overview").fetchone() == (1, 1)
    migration.upgrade()
    assert conn.execute("SELECT count(*) FROM geo_entities").fetchone()[0] == 1


def test_entity_constraints_and_cleanup(migration_db):
    conn, migration = migration_db
    migration.upgrade()
    insert_grid(conn)
    conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,source_id)
        VALUES ('d_raw','GRID:00166:v1:0:0','2025','test')""")
    with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
        conn.execute("""INSERT INTO admin_units(geo_code,name,geom)
            SELECT 'GRID:00166:v1:0:0','Sai loại',geom FROM admin_units LIMIT 1""")
    with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
        conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,source_id)
            VALUES ('q_raw','NO-SUCH-CELL','2025','test')""")
    with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
        conn.execute("""INSERT INTO grid_metrics(cell_id,grid_version,period,method_version,source_id)
            VALUES ('GRID:00166:v1:0:0','wrong','2025','test','test')""")
    # Loader SQL cũ vẫn đăng ký mã mới; xóa cha dọn cả chỉ tiêu ô và registry.
    conn.execute("INSERT INTO admin_units(geo_code,name,geom) SELECT 'NEW','Mới',geom FROM admin_units")
    assert conn.execute("SELECT entity_type FROM geo_entities WHERE geo_code='NEW'").fetchone() == ("admin",)
    conn.execute("DELETE FROM admin_units WHERE geo_code='00166'")
    assert conn.execute("SELECT count(*) FROM grid_cell").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM indicator_values").fetchone()[0] == 0
    assert conn.execute("SELECT geo_code FROM geo_entities").fetchall() == [("NEW",)]


def test_verification_evidence_and_active_view(migration_db):
    conn, migration = migration_db
    migration.upgrade()
    with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
        conn.execute("UPDATE pois SET verify_status='confirmed_open'")
    conn.execute("""UPDATE pois SET verify_status='confirmed_open',verified_at='2025-01-01',
        verification_source='Bằng chứng tổng hợp cho test'""")
    assert conn.execute("SELECT verified FROM pois").fetchone()[0] is True
    conn.execute("UPDATE pois SET verify_status='closed'")
    conn.execute("REFRESH MATERIALIZED VIEW area_stats")
    assert conn.execute("SELECT n_cafe,n_verified FROM area_overview").fetchone() == (0, 0)


def test_secondary_data_and_spatial_indexes(migration_db):
    conn, migration = migration_db
    migration.upgrade()
    insert_grid(conn)
    conn.execute("""INSERT INTO grid_metrics(cell_id,grid_version,period,method_version,source_id)
        VALUES ('GRID:00166:v1:0:0','v1','2025','v1','test')""")
    assert conn.execute("SELECT sample_size,survey_status FROM grid_metrics").fetchone() == (
        0,
        "not_collected",
    )
    with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
        conn.execute("UPDATE grid_metrics SET sample_size=200")
    conn.execute("""INSERT INTO market_insights(source_id,source_version,indicator_id,period,
        geography_scope,population_scope,study_sample_size,value,unit,method,source_page,
        source_url,limitations) VALUES ('test','v1','spend','2026-03','Hà Nội và TP.HCM',
        'Khách chuỗi',200,63,'nghìn đồng/khách','Hóa đơn','9','https://example.test',
        'Dữ liệu tổng hợp cho test, không đại diện Cầu Giấy')""")
    assert conn.execute("SELECT study_sample_size FROM market_insights").fetchone()[0] == 200
    assert conn.execute("SELECT sample_size FROM grid_metrics").fetchone()[0] == 0
    assert (
        conn.execute("""SELECT count(*) FROM pg_indexes WHERE schemaname=current_schema()
        AND indexdef LIKE '%USING gist%'""").fetchone()[0]
        >= 9
    )
