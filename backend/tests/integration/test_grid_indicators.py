"""Hình học tổng hợp, tính mét thật và lưu nguyên tử trên PostGIS test."""

import pytest

from pipelines.load import grid_indicators as indicators
from pipelines.load.common import ensure_sources
from pipelines.transform.grid import METHOD as POPULATION_METHOD
from tests.integration import test_migrations

pytestmark = pytest.mark.db
admin_db = test_migrations.migration_db
CELL = "GRID:00166:v1:0:0"


@pytest.fixture
def inputs_db(admin_db):
    conn, migration = admin_db
    migration.upgrade()
    conn.execute("UPDATE admin_units SET source_id='test'")
    conn.execute("DELETE FROM pois")
    ensure_sources(conn, ["osm_pois", "osm_roads", "worldpop"])
    test_migrations.insert_grid(conn)
    conn.execute(
        """INSERT INTO grid_metrics(cell_id,grid_version,period,method_version,population_cell,
        population_coverage,source_id) VALUES (%s,'v1','2025',%s,0,1,'worldpop')""",
        (CELL, POPULATION_METHOD),
    )
    for layer in ("pois", "roads"):
        conn.execute(
            """INSERT INTO data_coverage(source_id,layer,period,batch_id,status,geom)
            SELECT %s,%s,'snapshot','synthetic','complete',ST_Multi(ST_Buffer(
            representative_point::geography,1000)::geometry) FROM grid_cell""",
            (f"osm_{layer}", layer),
        )
    return conn


def poi(conn, code, category, distance=0, brand=None):
    conn.execute(
        """INSERT INTO pois(osm_id,category,geom,brand,source_id)
        SELECT %s,%s,ST_Project(representative_point::geography,%s,0)::geometry,%s,'osm_pois'
        FROM grid_cell WHERE cell_id=%s""",
        (code, category, distance, brand, CELL),
    )


def road(conn, code="way/1", distance=0):
    conn.execute(
        """INSERT INTO roads(osm_id,highway,geom,source_id)
        SELECT %s,'primary',ST_Multi(ST_MakeLine(
        ST_Project(representative_point::geography,%s,0)::geometry,
        ST_Project(representative_point::geography,%s,0)::geometry)),'osm_roads'
        FROM grid_cell WHERE cell_id=%s""",
        (code, distance, distance + 10, CELL),
    )


def result(conn, **kwargs):
    return indicators.compute(conn, "00166", "v1", "2025", **kwargs)


def test_400m_boundary_no_join_multiplication_and_status(inputs_db):
    conn = inputs_db
    for name, distance in (("center", 0), ("inside", 399), ("edge", 400), ("outside", 401), ("closed", 10)):
        poi(conn, name, "cafe", distance, "Chuỗi A" if name == "center" else None)
    conn.execute("""UPDATE pois SET verify_status='closed',verified_at='2026-12-15',
        verification_source='Fixture tổng hợp' WHERE osm_id='closed'""")
    conn.execute("""UPDATE pois SET verify_status='confirmed_open',verified_at='2026-12-15',
        verification_source='Fixture tổng hợp' WHERE osm_id='center'""")
    for i in range(3):
        poi(conn, f"school{i}", "education", 10)
        poi(conn, f"office{i}", "office", 10)
        road(conn, f"way/{i}", 10 + i)
    poi(conn, "bus", "transit", 200)
    report = result(conn)
    row = report["cells"][0]
    assert row["competitors_400m"] == 3
    assert row["education_400m"] == row["office_400m"] == 3
    assert row["verified_fraction"] == pytest.approx(1 / 3)
    assert row["values"]["c_raw"] == pytest.approx(1 + 1 / (1 + 399 / 400) + 0.5)
    assert row["nearest_road_m"] == pytest.approx(10, abs=0.001)
    assert row["nearest_transit_m"] == pytest.approx(200, abs=0.001)
    assert row["values"]["a_raw"] == pytest.approx(0.5 * 400 / 410 + 0.5 * 400 / 600)
    for kwargs in ({"excluded_ids": ("center",)}, {"excluded_brands": (" CHUỖI A ",)}):
        excluded = result(conn, **kwargs)
        values = excluded["cells"][0]["values"]
        assert values["q_raw"] == row["values"]["q_raw"]
        assert values["a_raw"] == row["values"]["a_raw"]
        assert values["c_raw"] == pytest.approx(row["values"]["c_raw"] - 1)
        with pytest.raises(ValueError, match="xem trước"):
            indicators.save(conn, excluded)
    indicators.save(conn, report)
    indicators.save(conn, report)
    assert conn.execute("SELECT count(*) FROM grid_metrics").fetchone()[0] == 2
    assert conn.execute("SELECT count(*) FROM indicator_values WHERE geo_code=%s", (CELL,)).fetchone()[0] == 4
    assert conn.execute(
        "SELECT sample_size,survey_status FROM grid_metrics WHERE source_id<>'worldpop'"
    ).fetchone() == (0, "not_collected")


def test_partial_missing_and_empty_sources(inputs_db):
    conn = inputs_db
    row = result(conn)["cells"][0]
    assert row["values"] == dict(q_raw=50, a_raw=None, c_raw=0, d_raw=None)
    assert row["verified_fraction"] is None
    conn.execute("UPDATE data_coverage SET status='partial'")
    row = result(conn)["cells"][0]
    assert all(v is None for v in row["values"].values())
    conn.execute("DELETE FROM data_coverage")
    conn.execute("UPDATE grid_metrics SET population_cell=NULL,population_coverage=0")
    assert result(conn)["cells"][0]["quality"]["q_raw"] == "population_missing"


def test_buffer_poi_outside_ward_and_coverage_geometry(inputs_db):
    conn = inputs_db
    # Thu nhỏ phường quanh điểm đại diện: quán 300 m vẫn thuộc vùng đệm và được tính.
    conn.execute("""UPDATE admin_units SET geom=ST_Multi(ST_Buffer(
        (SELECT representative_point FROM grid_cell)::geography,50)::geometry) WHERE geo_code='00166'""")
    poi(conn, "outside-ward", "cafe", 300)
    assert result(conn)["cells"][0]["competitors_400m"] == 1
    conn.execute("""UPDATE data_coverage SET geom=ST_Multi(ST_Buffer(
        (SELECT representative_point FROM grid_cell)::geography,200)::geometry)""")
    assert result(conn)["cells"][0]["values"]["c_raw"] is None


def test_period_selection_and_transaction_rollback(inputs_db):
    conn = inputs_db
    assert indicators.compute(conn, "00166", "v1", "2024")["cells"][0]["values"]["q_raw"] is None
    report = result(conn)
    with pytest.raises(RuntimeError), conn.transaction():
        indicators.save(conn, report)
        raise RuntimeError("Mô phỏng lỗi batch, rollback toàn bộ")
    assert conn.execute("SELECT count(*) FROM grid_metrics").fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM indicator_values WHERE geo_code=%s", (CELL,)).fetchone()[0] == 0
