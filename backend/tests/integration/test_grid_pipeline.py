"""Độ phủ, kích thước mét, bất biến phiên bản và population nullable của lưới."""

import pytest

from pipelines.load import grid
from pipelines.load.common import ensure_sources
from tests.integration import test_migrations

pytestmark = pytest.mark.db
admin_db = test_migrations.migration_db


@pytest.fixture
def grid_db(admin_db):
    conn, migration = admin_db
    migration.upgrade()
    # Hình mét biết trước: 500×500 m, dịch khỏi gốc lưới để có cả ô trong và ô biên.
    conn.execute("""UPDATE admin_units SET geom=ST_Multi(ST_Transform(
        ST_MakeEnvelope(500125,2300125,500625,2300625,32648),4326)),source_id='test' WHERE geo_code='00166'""")
    return conn


def test_geometry_partition_representatives_and_repeat_ids(grid_db):
    conn = grid_db
    report = grid.build_grid(conn, "00166", "test-v1")
    assert report["cells"] == 9
    ids = conn.execute("SELECT cell_id FROM grid_cell ORDER BY cell_id").fetchall()
    grid.build_grid(conn, "00166", "test-v1")
    assert ids == conn.execute("SELECT cell_id FROM grid_cell ORDER BY cell_id").fetchall()
    union_error, overlap, max_area = conn.execute("""WITH g AS (
        SELECT ST_Union(ST_Transform(geom,32648)) u,sum(ST_Area(ST_Transform(geom,32648))) s,
            max(ST_Area(ST_Transform(geom,32648))) m FROM grid_cell)
        SELECT ST_Area(ST_SymDifference(u,ST_Transform(a.geom,32648))),s-ST_Area(u),m
        FROM g,admin_units a WHERE a.geo_code='00166'""").fetchone()
    assert union_error < 0.01 and abs(overlap) < 0.01 and abs(max_area - 62500) < 0.01
    assert conn.execute("SELECT bool_and(ST_Covers(geom,representative_point)) FROM grid_cell").fetchone()[0]
    width, height = conn.execute("""SELECT ST_XMax(g)-ST_XMin(g),ST_YMax(g)-ST_YMin(g)
        FROM (SELECT ST_Transform(geom,32648) g FROM grid_cell ORDER BY
            ST_Area(ST_Transform(geom,32648)) DESC LIMIT 1) t""").fetchone()
    assert abs(width - 250) < 0.01 and abs(height - 250) < 0.01
    assert len(grid.export_geojson(conn, "00166", "test-v1")["features"]) == 9


def test_changed_boundary_requires_new_version_and_preserves_dependents(grid_db):
    conn = grid_db
    grid.build_grid(conn, "00166", "v1")
    conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,source_id,value)
        SELECT 'q_raw',cell_id,'2025','test',7 FROM grid_cell LIMIT 1""")
    conn.execute("UPDATE admin_units SET geom=ST_Multi(ST_Buffer(geom,.0001)) WHERE geo_code='00166'")
    with pytest.raises(ValueError, match="phiên bản"), conn.transaction():
        grid.build_grid(conn, "00166", "v1")
    report = grid.build_grid(conn, "00166", "v2")
    assert report["version_mapping"] and all(m["overlap_m2"] > 0 for m in report["version_mapping"])
    assert conn.execute("SELECT count(*) FROM grid_cell WHERE grid_version='v1'").fetchone()[0] == 9
    assert conn.execute("SELECT value FROM indicator_values WHERE indicator_id='q_raw'").fetchone()[0] == 7


def test_population_metadata_no_pixels_and_rerun(grid_db):
    conn = grid_db
    grid.build_grid(conn, "00166", "v1")
    ensure_sources(conn, ["worldpop"])
    row, col = conn.execute("SELECT row_index,col_index FROM grid_cell ORDER BY cell_id LIMIT 1").fetchone()
    groups = {
        (row, col): {
            "pixels_total": 1,
            "pixels_valid": 1,
            "available_sum": 0.0,
            "population": 0.0,
            "coverage": 1.0,
        }
    }
    report = grid.save_population(conn, "00166", "v1", "2025", groups, {"test": True})
    assert report["cells_complete_population"] == 1 and report["cells_missing_population"] == 8
    grid.save_population(conn, "00166", "v1", "2025", groups, {"test": True})
    assert conn.execute("SELECT count(*) FROM grid_metrics").fetchone()[0] == 9
    values = conn.execute("SELECT population_cell,metadata FROM grid_metrics").fetchall()
    assert sum(v is None for v, _ in values) == 8
    assert all(m["reason"] == "no_pixel_centers" for v, m in values if v is None)
    assert report["population_total"] is None
