"""Phạm vi 800 m, bảo toàn dữ liệu và transaction nạp OSM/WorldPop."""

import json
from contextlib import contextmanager

import pytest
from shapely.geometry import Point, shape

from pipelines import run
from pipelines.load import common
from pipelines.load.admin_boundaries import GEOGRAPHY_VERSION
from pipelines.load.osm import load_boundaries, load_pois
from pipelines.load.population import replace_worldpop
from pipelines.load.scope import record_coverage, ward_scope
from tests.integration import test_admin_boundaries, test_migrations

pytestmark = pytest.mark.db
admin_db = test_migrations.migration_db


@pytest.fixture
def scoped_db(admin_db):
    conn, rows = test_admin_boundaries.prepare(admin_db)
    test_admin_boundaries.load(conn, rows, test_admin_boundaries.MANIFEST, apply=True)
    common.ensure_sources(conn, ["osm_pois", "worldpop", "osm_boundaries"])
    return conn


def test_scope_uses_meter_buffer_and_bbox_corners_are_excluded(scoped_db):
    scope = ward_scope(scoped_db, "00166")
    assert scope["status"] == "complete"
    fetch = shape(scope["fetch_geom"])
    assert fetch.covers(Point(105.095, 21.11))  # Ngoài phường nhưng cách mép dưới 800 m.
    south, west, north, east = scope["download_bbox_south_west_north_east"]
    assert not fetch.covers(Point(west + 1e-8, south + 1e-8))
    counts = load_pois(
        scoped_db,
        {
            "node/inside": (None, "cafe", 105.095, 21.11),
            "node/corner": (None, "cafe", west + 1e-8, south + 1e-8),
        },
        coverage_geom=scope["coverage_geom"],
    )
    assert counts["inserted"] == 1 and counts["outside"] == 1
    small = ward_scope(scoped_db, "00166", (21.1, 105.1, 21.12, 105.12))
    assert small["status"] == "partial"
    with pytest.raises(ValueError, match="BBOX"):
        ward_scope(scoped_db, "00166", (0, 0, 1, 1))
    with pytest.raises(ValueError, match="mã phường"):
        ward_scope(scoped_db, "01")


def test_upsert_keeps_ids_brand_verification_and_absent_points(scoped_db):
    conn = scoped_db
    load_pois(conn, {"node/1": ("A", "cafe", 105.11, 21.11), "node/absent": ("Giữ", "cafe", 105.11, 21.11)})
    original = conn.execute("SELECT id FROM pois WHERE osm_id='node/1'").fetchone()[0]
    conn.execute("UPDATE pois SET brand='Thương hiệu gốc' WHERE osm_id='node/1'")
    load_pois(conn, {"node/1": ("B", "cafe", 105.111, 21.11)})
    assert conn.execute("SELECT id,name,brand,observed_at FROM pois WHERE osm_id='node/1'").fetchone() == (
        original,
        "B",
        "Thương hiệu gốc",
        None,
    )
    conn.execute("""UPDATE pois SET verify_status='confirmed_open',verified_at='2025-01-01',
        verification_source='Bằng chứng tổng hợp để test' WHERE osm_id='node/1'""")
    result = load_pois(conn, {"node/1": ("Không được ghi đè", "office", 106, 22)})
    assert result["protected"] == 1
    assert conn.execute("SELECT name,verified,verify_status FROM pois WHERE osm_id='node/1'").fetchone() == (
        "B",
        True,
        "confirmed_open",
    )
    assert conn.execute("SELECT count(*) FROM pois WHERE osm_id='node/absent'").fetchone()[0] == 1


def test_worldpop_only_updates_requested_code_period_and_keeps_other_sources(scoped_db):
    conn = scoped_db
    replace_worldpop(
        conn, [("00166", "2025", 100, "test"), ("01", "2025", 500, "test"), ("00166", "2024", 90, "test")]
    )
    conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,value,source_id)
        VALUES ('population','00166','2025',700,'test')""")
    replace_worldpop(conn, [("00166", "2025", 120, "test")])
    assert conn.execute("""SELECT geo_code,period,value FROM indicator_values
        WHERE source_id='worldpop' ORDER BY geo_code,period""").fetchall() == [
        ("00166", "2024", 90),
        ("00166", "2025", 120),
        ("01", "2025", 500),
    ]
    assert conn.execute("SELECT value FROM indicator_values WHERE source_id='test'").fetchone()[0] == 700
    assert conn.execute("""SELECT observation_status,geography_version FROM indicator_values
        WHERE source_id='worldpop' AND geo_code='00166' AND period='2025'""").fetchone() == (
        "modeled",
        GEOGRAPHY_VERSION,
    )
    replace_worldpop(conn, [("00166", "2025", None, "Thiếu nodata")])
    assert (
        conn.execute(
            "SELECT value FROM indicator_values WHERE source_id='worldpop' "
            "AND geo_code='00166' AND period='2025'"
        ).fetchone()[0]
        is None
    )


def test_boundary_loader_does_not_delete_units_outside_batch(scoped_db):
    scope = ward_scope(scoped_db, "00166")
    load_boundaries(
        scoped_db, [{"geo_code": "OSM-Rtest", "name": "Tổng hợp", "geom": shape(scope["analysis_geom"])}]
    )
    assert scoped_db.execute("SELECT count(*) FROM admin_units").fetchone()[0] == 37


def test_offline_coverage_is_partial(scoped_db):
    scope = ward_scope(scoped_db, "00166")
    record_coverage(
        scoped_db,
        scope,
        source="osm_pois",
        layer="pois",
        period="snapshot",
        batch="test",
        metadata={},
        offline=True,
    )
    assert scoped_db.execute("SELECT status FROM data_coverage").fetchone()[0] == "partial"


def test_osm_cli_rolls_back_pois_when_roads_fail(scoped_db, tmp_path, monkeypatch):
    @contextmanager
    def connect():
        with scoped_db.transaction():
            yield scoped_db

    raw = tmp_path / "input.json"
    raw.write_text(
        json.dumps(
            {
                "elements": [
                    {"type": "node", "id": 991, "lon": 105.11, "lat": 21.11, "tags": {"amenity": "cafe"}}
                ]
            }
        )
    )

    def fail(_):
        raise ValueError("Lỗi nguồn đường tổng hợp để test")

    monkeypatch.setattr(common, "connect", connect)
    monkeypatch.setattr(common, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(run.osm_extract, "fetch_roads", fail)
    monkeypatch.delenv("BBOX", raising=False)
    monkeypatch.delenv("ADMIN_LEVEL", raising=False)
    with pytest.raises(ValueError, match="Lỗi nguồn đường"):
        run.main(["osm", "--input", str(raw), "--out", str(tmp_path / "report.json")])
    assert scoped_db.execute("SELECT count(*) FROM pois WHERE osm_id='node/991'").fetchone()[0] == 0
    assert scoped_db.execute("SELECT count(*) FROM data_coverage").fetchone()[0] == 0
