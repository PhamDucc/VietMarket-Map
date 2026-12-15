"""Đường được nạp lặp an toàn; đường và xe buýt bên ngoài phường vẫn được giữ."""

import pytest
from shapely.geometry import box, mapping

from pipelines.load.common import ensure_sources
from pipelines.load.osm import load_pois
from pipelines.load.roads import load_roads
from pipelines.load.scope import ward_scope
from tests.integration import test_admin_boundaries, test_migrations
from tests.unit.test_roads import way

pytestmark = pytest.mark.db
admin_db = test_migrations.migration_db


@pytest.fixture
def road_db(admin_db):
    conn, rows = test_admin_boundaries.prepare(admin_db)
    test_admin_boundaries.load(conn, rows, test_admin_boundaries.MANIFEST, apply=True)
    ensure_sources(conn, ["osm_roads", "osm_pois"])
    return conn, ward_scope(conn, "00166")


def test_repeat_preserves_full_way_and_absent_or_other_source(road_db):
    conn, scope = road_db
    data = {
        "elements": [
            way(1, coords=[(105.08, 21.11), (105.14, 21.11)]),
            way(2, coords=[(105.11, 21.1), (105.11, 21.12)]),
            way(3, coords=[(106, 22), (106.01, 22)]),
        ]
    }
    data["elements"][0]["timestamp"] = "2025-07-01T12:00:00Z"
    assert load_roads(conn, data, scope["coverage_geom"]) == 2
    assert load_roads(conn, data, scope["coverage_geom"]) == 2
    assert conn.execute("SELECT count(*) FROM roads").fetchone()[0] == 2
    assert conn.execute("SELECT ST_XMin(geom),ST_XMax(geom) FROM roads WHERE osm_id='way/1'").fetchone() == (
        105.08,
        105.14,
    )
    del data["elements"][0]["timestamp"]
    load_roads(conn, {"elements": [data["elements"][0]]}, scope["coverage_geom"])
    assert (
        str(conn.execute("SELECT observed_at FROM roads WHERE osm_id='way/1'").fetchone()[0]) == "2025-07-01"
    )
    assert conn.execute("SELECT count(*) FROM roads WHERE osm_id='way/2'").fetchone()[0] == 1
    conn.execute("UPDATE roads SET source_id='test',name='Nguồn khác' WHERE osm_id='way/1'")
    assert load_roads(conn, {"elements": [data["elements"][0]]}, scope["coverage_geom"]) == 0
    assert conn.execute("SELECT name FROM roads WHERE osm_id='way/1'").fetchone()[0] == "Nguồn khác"


def test_bad_batch_is_checked_before_first_write(road_db):
    conn, scope = road_db
    with pytest.raises(ValueError):
        load_roads(conn, {"elements": [way(1), way(2, coords=[])]}, scope["coverage_geom"])
    assert conn.execute("SELECT count(*) FROM roads").fetchone()[0] == 0


def test_point_touch_is_excluded_but_boundary_segment_is_kept(road_db):
    conn, _ = road_db
    coverage = mapping(box(105, 21, 105.02, 21.02))
    data = {
        "elements": [way(1, coords=[(104.99, 20.99), (105, 21)]), way(2, coords=[(105, 21), (105.02, 21)])]
    }
    assert load_roads(conn, data, coverage) == 1
    assert conn.execute("SELECT osm_id FROM roads").fetchall() == [("way/2",)]


def test_nearest_road_and_transit_across_ward_boundary(road_db):
    conn, scope = road_db
    # Phường kết thúc tại lon 105.12; đường/điểm buýt ở phía đông, cách khoảng 208 m.
    load_roads(
        conn, {"elements": [way(1, coords=[(105.122, 21.105), (105.122, 21.115)])]}, scope["coverage_geom"]
    )
    load_pois(
        conn, {"node/bus": ("Bến tổng hợp", "transit", 105.122, 21.11)}, coverage_geom=scope["coverage_geom"]
    )
    road_m = conn.execute("""SELECT min(ST_Distance(r.geom::geography,p.g::geography))
        FROM roads r CROSS JOIN (SELECT ST_SetSRID(ST_MakePoint(105.12,21.11),4326) g) p
        WHERE ST_DWithin(r.geom::geography,p.g::geography,800)""").fetchone()[0]
    transit_m = conn.execute("""SELECT ST_Distance(geom::geography,
        ST_SetSRID(ST_MakePoint(105.12,21.11),4326)::geography) FROM pois WHERE osm_id='node/bus'""").fetchone()[
        0
    ]
    assert 200 < road_m < 220 and 200 < transit_m < 220
    assert conn.execute("""SELECT NOT ST_Intersects(a.geom,r.geom) FROM admin_units a,roads r
        WHERE a.geo_code='00166'""").fetchone()[0]
