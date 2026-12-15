"""Tổng đủ tỉnh, batch thiếu và API không trộn kỳ/không phân bổ xuống phường."""

from decimal import Decimal

import pytest
from psycopg.rows import dict_row

from pipelines.extract.population_province import province_codes, validate
from pipelines.load.population_province import load
from tests.integration import test_admin_boundaries, test_migrations
from tests.unit.test_population_province import province_row

pytestmark = pytest.mark.db
admin_db = test_migrations.migration_db


@pytest.fixture
def province_db(admin_db):
    conn, rows = test_admin_boundaries.prepare(admin_db)
    test_admin_boundaries.load(conn, rows, test_admin_boundaries.MANIFEST, apply=True)
    return conn


def full_rows(period="2025"):
    return validate([province_row(c, period) for c in sorted(province_codes())])


def test_total_rerun_preserves_ward_and_old_period(province_db):
    conn = province_db
    conn.execute("""INSERT INTO indicator_values(indicator_id,geo_code,period,value,source_id)
        VALUES('population','00166','2025',123,'test')""")
    report = load(conn, full_rows(), {"test": True})
    load(conn, full_rows(), {"test": True})
    assert Decimal(report["national_population"]) == 42500
    assert (
        conn.execute("SELECT count(*) FROM indicator_values WHERE source_id LIKE '%province%'").fetchone()[0]
        == 35
    )
    assert conn.execute("SELECT value FROM indicator_values WHERE geo_code='00166'").fetchone()[0] == 123
    load(conn, full_rows("2024"), {"test": True})
    assert (
        conn.execute(
            "SELECT count(*) FROM indicator_values WHERE period='2025' AND geo_code='VN'"
        ).fetchone()[0]
        == 1
    )


def test_api_uses_one_period_and_does_not_fallback_to_old_values(province_db, client, monkeypatch):
    from app.repositories import regions

    conn = province_db
    load(conn, full_rows("2024"), {"test": True})
    load(conn, full_rows(), {"test": True})

    def query(statement, params=None):
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(statement, params)
            return cursor.fetchall()

    monkeypatch.setattr(regions, "query", query)
    monkeypatch.setattr(regions, "query_one", lambda s, p=None: next(iter(query(s, p)), None))
    fc = client.get("/api/v1/regions", params={"level": "tinh", "parent": "VN"}).json()
    assert len(fc["features"]) == 34
    assert {f["properties"]["pop_period"] for f in fc["features"]} == {"2025"}
    profile = client.get("/api/v1/regions/01/profile").json()
    assert profile["population"] == 1250 and profile["pop_level"] == "tinh" and profile["parent_code"] == "VN"
    assert profile["pop_unit"] == "người" and any(
        s["source_id"] == "test_province" for s in profile["sources"]
    )
    assert client.get("/api/v1/regions/VN/profile").json()["population"] == 42500
    assert client.get("/api/v1/regions/00166/profile").json()["population"] is None
    # Batch mới thiếu một tỉnh trong cùng kỳ: không để tỉnh cũ hoặc tổng cũ hiện như batch đầy đủ.
    load(conn, validate([province_row("01")]), {"test": True})
    assert client.get("/api/v1/regions/04/profile").json()["population"] is None
    nation = client.get("/api/v1/regions/VN/profile").json()
    assert nation["population"] is None and any("Thiếu 33" in note for note in nation["notes"])
    # Một tỉnh có năm mới hơn không kéo các tỉnh khác sang kỳ riêng.
    load(conn, validate([province_row("01", "2026")]), {"test": True})
    assert client.get("/api/v1/regions/04/profile").json()["pop_period"] == "2026"
    assert client.get("/api/v1/regions/04/profile").json()["population"] is None


def test_geography_mismatch_rolls_back(province_db):
    conn = province_db
    conn.execute("UPDATE admin_units SET geography_version='old' WHERE geo_code='04'")
    with pytest.raises(ValueError, match="catalog"), conn.transaction():
        load(conn, full_rows(), {})
    assert (
        conn.execute(
            "SELECT count(*) FROM indicator_values WHERE source_id LIKE 'province_sum:%'"
        ).fetchone()[0]
        == 0
    )
