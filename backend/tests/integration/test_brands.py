"""Nhập tag thương hiệu có phạm vi, không thay xác minh/ID và không đoán từ tên."""

import json

import pytest

from pipelines.load import brands, common, osm
from pipelines.transform.brands import parse
from pipelines.transform.osm import parse_pois
from tests.integration import test_migrations
from tests.unit.test_brands import raw

pytestmark = pytest.mark.db
admin_db = test_migrations.migration_db


@pytest.fixture
def brands_db(admin_db):
    conn, migration = admin_db
    migration.upgrade()
    common.ensure_sources(conn, ["osm_pois"])
    coverage = json.loads(
        conn.execute("SELECT ST_AsGeoJSON(geom) FROM admin_units WHERE geo_code='00166'").fetchone()[0]
    )
    return conn, coverage


def test_regular_osm_import_and_repeat_preserve_identity_and_verification(brands_db):
    conn, coverage = brands_db
    data = raw({"brand": " A ", "brand:wikidata": "Q123"})
    records = parse(data, {"raw_sha256": "synthetic"})
    osm.load_pois(conn, parse_pois(data), coverage_geom=coverage, brand_records=records)
    original_id = conn.execute("SELECT id FROM pois WHERE osm_id='node/1'").fetchone()[0]
    assert conn.execute(
        "SELECT brand,verified,verify_status,verified_at FROM pois WHERE osm_id='node/1'"
    ).fetchone() == ("A", False, "unverified", None)
    conn.execute("""UPDATE pois SET verify_status='confirmed_open',verified_at='2026-01-01',
        verification_source='Bằng chứng tổng hợp cho test' WHERE osm_id='node/1'""")
    before = conn.execute(
        "SELECT id,brand,brand_source,verify_status,verified_at,verification_source FROM pois WHERE osm_id='node/1'"
    ).fetchone()
    result = osm.load_pois(conn, parse_pois(data), coverage_geom=coverage, brand_records=records)
    assert result["protected"] == 1 and result["brands_unchanged"] == 1
    assert (
        conn.execute(
            "SELECT id,brand,brand_source,verify_status,verified_at,verification_source FROM pois WHERE osm_id='node/1'"
        ).fetchone()
        == before
    )
    assert before[0] == original_id


def test_missing_tags_manual_metadata_and_older_snapshot_are_preserved(brands_db):
    conn, coverage = brands_db
    data = raw({"brand": "A"})
    osm.load_pois(conn, parse_pois(data), coverage_geom=coverage, brand_records=parse(data, {}))
    before = conn.execute("SELECT brand,brand_source FROM pois WHERE osm_id='node/1'").fetchone()
    brands.load(conn, parse(raw(), {}), coverage)
    assert conn.execute("SELECT brand,brand_source FROM pois WHERE osm_id='node/1'").fetchone() == before
    assert (
        brands.load(conn, parse(raw({"brand": "B"}, snapshot="2026-01-01T00:00:00Z"), {}), coverage)[
            "protected"
        ]
        == 1
    )
    conn.execute(
        "UPDATE pois SET brand='Thủ công',brand_source='https://example.org/evidence' WHERE osm_id='node/1'"
    )
    assert brands.load(conn, parse(data, {}), coverage)["protected"] == 1
    assert conn.execute("SELECT brand,brand_source FROM pois WHERE osm_id='node/1'").fetchone() == (
        "Thủ công",
        "https://example.org/evidence",
    )


def test_name_collision_ambiguous_wikidata_only_and_outside_scope(brands_db):
    conn, coverage = brands_db
    for number, tags in [
        (1, {}),
        (2, {}),
        (3, {"brand": "A;B"}),
        (4, {"brand:wikidata": "Q123"}),
        (5, {"brand": "A", "brand:wikidata": "Q123"}),
    ]:
        data = raw(tags, number=number)
        osm.load_pois(conn, parse_pois(data), coverage_geom=coverage, brand_records=parse(data, {}))
    # Nguồn khác và quán ngoài phạm vi không bị sửa bởi loader tag OSM.
    osm.load_pois(
        conn, {"node/6": ("Ngoài", "cafe", 106, 22), "node/7": ("Nguồn khác", "cafe", 105.005, 21.005)}
    )
    conn.execute("UPDATE pois SET source_id='test' WHERE osm_id='node/7'")
    records = {**parse(raw({"brand": "X"}, number=6), {}), **parse(raw({"brand": "X"}, number=7), {})}
    counts = brands.load(conn, records, coverage)
    assert counts["outside_or_not_loaded"] == 1 and counts["protected"] == 1
    assert (
        conn.execute(
            "SELECT brand FROM pois WHERE osm_id IN ('node/1','node/2','node/3','node/4','node/6','node/7')"
        ).fetchall()
        == [(None,)] * 6
    )
    report = brands.export(conn, "00166", coverage)
    assert report["source_coverage"] is None
    assert len(report["candidate_groups"]) == 1
    group = report["candidate_groups"][0]
    assert group["identity"] == "wikidata:Q123" and group["osm_ids"] == ["node/4", "node/5"]
    conn.execute("""UPDATE pois SET verify_status='closed',verified_at='2026-01-01',
        verification_source='Fixture test' WHERE osm_id='node/5'""")
    assert brands.export(conn, "00166", coverage)["candidate_groups"][0]["osm_ids"] == ["node/4"]


def test_newer_snapshot_changes_brand_only_and_transaction_rolls_back(brands_db):
    conn, coverage = brands_db
    data = raw({"brand": "A"})
    osm.load_pois(conn, parse_pois(data), coverage_geom=coverage, brand_records=parse(data, {}))
    before = conn.execute(
        "SELECT id,name,geom,observed_at,verified,verify_status,verified_at FROM pois WHERE osm_id='node/1'"
    ).fetchone()
    new = parse(raw({"brand": "B"}, snapshot="2026-12-15T00:00:00Z"), {})
    with pytest.raises(RuntimeError), conn.transaction():
        brands.load(conn, new, coverage)
        raise RuntimeError("Lỗi giả lập cuối batch")
    assert conn.execute("SELECT brand FROM pois WHERE osm_id='node/1'").fetchone()[0] == "A"
    assert brands.load(conn, new, coverage)["updated"] == 1
    assert (
        conn.execute(
            "SELECT id,name,geom,observed_at,verified,verify_status,verified_at FROM pois WHERE osm_id='node/1'"
        ).fetchone()
        == before
    )
