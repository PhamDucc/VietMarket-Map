"""API phân biệt báo cáo ngoài nhóm với khảo sát địa phương chưa thu thập."""

import copy

import pytest
from psycopg.rows import dict_row

from app.repositories import survey
from pipelines.load.market_insights import load
from tests.integration import test_market_insights, test_migrations

pytestmark = pytest.mark.db
admin_db = test_migrations.migration_db
market_db = test_market_insights.market_db
CELL = "GRID:00166:v1:0:0"
SECOND_CELL = "GRID:00166:v1:1:0"


@pytest.fixture
def summary_db(market_db, monkeypatch):
    conn, rows = market_db
    test_migrations.insert_grid(conn)
    # Hai mã ô tổng hợp chỉ để kiểm tra hợp đồng API, không mô phỏng phân bố khách hàng.
    conn.execute(
        """INSERT INTO grid_cell(cell_id,geo_code,grid_version,row_index,col_index,geom,representative_point)
        SELECT %s,geo_code,grid_version,1,0,geom,representative_point FROM grid_cell WHERE cell_id=%s""",
        (SECOND_CELL, CELL),
    )

    def query(statement, params=None):
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(statement, params)
            return cursor.fetchall()

    monkeypatch.setattr(survey, "query", query)
    monkeypatch.setattr(
        survey, "query_one", lambda statement, params=None: next(iter(query(statement, params)), None)
    )
    return conn, rows


def assert_local_missing(body):
    assert body["sample_size"] == 0 and body["insufficient_sample"] is True
    assert body["survey_status"] == "not_collected" and body["d_raw"] is None
    for group in ("needs", "preferences", "behavior"):
        assert body[group]["reason"]
        assert all(value is None for field, value in body[group].items() if field != "reason")


def test_ward_and_cells_share_references_without_local_inference(summary_db, client):
    conn, rows = summary_db
    load(conn, rows)
    original = conn.execute("SELECT * FROM indicator_values ORDER BY indicator_id").fetchall()
    responses = []
    for code in ("00166", CELL, SECOND_CELL):
        response = client.get("/api/v1/survey/summary", params={"geo_code": code})
        assert response.status_code == 200
        body = response.json()
        assert body["geo_code"] == code
        assert_local_missing(body)
        responses.append(body)
    ward, first, second = responses
    assert ward["level"] == "xa_phuong" and ward["grid_version"] is None
    assert first["level"] == "grid" and first["parent_code"] == "00166" and first["grid_version"] == "v1"
    assert ward["reference_insights"] == first["reference_insights"] == second["reference_insights"]
    references = first["reference_insights"]
    assert len(references) == 2
    spending = next(r for r in references if r["indicator_id"] == "average_spending_per_guest")
    assert spending["value"] == 12.5 and spending["unit"] == "VND/khách/lượt"
    assert spending["study_sample_size"] == 20 and spending["denominator"] is None
    assert spending["source_page"] == "2" and spending["source_url"] == "https://example.org/synthetic.pdf"
    assert spending["geography_scope"] == "Hai thành phố tổng hợp"
    assert spending["population_scope"] == "Mẫu thử, không phải Cầu Giấy"
    assert spending["method"] and spending["limitations"] and spending["source_name"]
    assert all(
        r["is_local_estimate"] is False and r["observation_status"] == "secondary_report" for r in references
    )
    missing = next(r for r in references if r["value"] is None)
    assert missing["missing_reason"] == "Nguồn thử không nêu"
    assert conn.execute("SELECT * FROM indicator_values ORDER BY indicator_id").fetchall() == original


def test_empty_references_are_not_empty_local_survey(summary_db, client):
    body = client.get("/api/v1/survey/summary", params={"geo_code": CELL}).json()
    assert_local_missing(body)
    assert body["reference_insights"] == []
    assert "Chưa có báo cáo" in body["reference_note"]


def test_reference_periods_versions_keep_separate_study_sizes(summary_db, client):
    conn, rows = summary_db
    load(conn, rows)
    newer = copy.deepcopy(rows)
    for row in newer:
        row.update(source_version="v2", period="2026-04", study_sample_size=30)
        row["metadata"]["raw_sha256"] = "synthetic-v2"
    load(conn, newer)
    body = client.get("/api/v1/survey/summary", params={"geo_code": CELL}).json()
    assert_local_missing(body)
    assert len(body["reference_insights"]) == 4
    assert {
        (r["period"], r["source_version"], r["study_sample_size"]) for r in body["reference_insights"]
    } == {("2026-03", "v1", 20), ("2026-04", "v2", 30)}


@pytest.mark.parametrize("code", ["KHONG-CO", "GRID:00166:v9:0:0", "' OR true --", "01"])
def test_unknown_and_province_are_404(summary_db, client, code):
    conn, _ = summary_db
    conn.execute("""INSERT INTO admin_units(geo_code,name,level,geom)
        SELECT '01','Tỉnh tổng hợp','tinh',geom FROM admin_units WHERE geo_code='00166'""")
    response = client.get("/api/v1/survey/summary", params={"geo_code": code})
    assert response.status_code == 404
    assert response.json() == {"detail": "Không tìm thấy phường hoặc ô lưới"}


@pytest.mark.parametrize("params", [{}, {"geo_code": ""}, {"geo_code": "x" * 251}])
def test_missing_or_overlong_code_is_422(client, params):
    assert client.get("/api/v1/survey/summary", params=params).status_code == 422
