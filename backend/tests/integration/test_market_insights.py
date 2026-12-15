"""Nhập thống kê nghiên cứu tổng hợp không làm đổi chỉ tiêu địa bàn/lưới."""

import copy
from decimal import Decimal

import pytest
from psycopg.errors import CheckViolation

from pipelines.load.market_insights import load
from pipelines.transform.market_insights import normalize
from tests.integration import test_migrations

pytestmark = pytest.mark.db
admin_db = test_migrations.migration_db


@pytest.fixture
def market_db(admin_db):
    conn, migration = admin_db
    migration.upgrade()
    data = dict(
        source_id="synthetic_study",
        source_version="v1",
        source_name="Nghiên cứu tổng hợp cho test",
        source_url="https://example.org/synthetic.pdf",
        period="2026-03",
        geography_scope="Hai thành phố tổng hợp",
        population_scope="Mẫu thử, không phải Cầu Giấy",
        method="Dữ liệu tổng hợp cho kiểm thử",
        limitations="Không dùng để báo cáo số liệu thật",
        reviewed_at="2026-12-15",
        page_count=3,
        study_sample_size=20,
        insights=[
            dict(
                indicator_id="average_spending_per_guest",
                indicator_name="Chi tiêu test",
                value="12.50",
                unit="VND/khách/lượt",
                source_page="2",
            ),
            dict(
                indicator_id="promotion_receipt_share",
                indicator_name="Tỷ lệ thiếu test",
                value=None,
                unit="%",
                source_page="3",
                metadata=dict(missing_reason="Nguồn thử không nêu"),
            ),
        ],
    )
    return conn, normalize(data, dict(raw_sha256="synthetic-hash", catalog_sha256="synthetic-catalog"))


def test_rerun_preserves_decimal_null_and_local_indicators(market_db):
    conn, rows = market_db
    test_migrations.insert_grid(conn)
    before = conn.execute("SELECT * FROM indicator_values ORDER BY indicator_id").fetchall()
    first = load(conn, rows)
    load(conn, rows)
    actual = conn.execute("""SELECT value,denominator,study_sample_size,source_page,geography_scope,metadata
        FROM market_insights ORDER BY insight_id""").fetchall()
    assert len(actual) == 2 and actual[0][0] == Decimal("12.50") and actual[1][0] is None
    assert actual[0][1:4] == (None, 20, "2")
    assert actual[0][5]["local_survey"] is False
    assert conn.execute("SELECT * FROM indicator_values ORDER BY indicator_id").fetchall() == before
    assert first["local_survey"] == dict(
        sample_size=0, insufficient_sample=True, survey_status="not_collected", d_raw=None
    )


def test_versions_periods_scopes_and_samples_are_not_combined(market_db):
    conn, rows = market_db
    load(conn, rows)
    second = copy.deepcopy(rows)
    for row in second:
        row.update(source_version="v2", period="2026-04", study_sample_size=30)
        row["metadata"]["raw_sha256"] = "another-synthetic-hash"
    load(conn, second)
    assert conn.execute("SELECT count(*) FROM market_insights").fetchone()[0] == 4
    assert conn.execute("SELECT DISTINCT study_sample_size FROM market_insights ORDER BY 1").fetchall() == [
        (20,),
        (30,),
    ]


def test_source_change_and_failed_batch_rollback(market_db):
    conn, rows = market_db
    load(conn, rows)
    changed = copy.deepcopy(rows)
    changed[0]["metadata"]["raw_sha256"] = "changed"
    with pytest.raises(ValueError, match="PDF khác"), conn.transaction():
        load(conn, changed)
    for row in changed:
        row["source_id"] = "new_synthetic"
        row["metadata"]["raw_sha256"] = "new"
    # Lỗi SQL ở dòng hai phải hủy cả dòng một và nguồn mới trong transaction.
    changed[1]["denominator"] = 0
    with pytest.raises(CheckViolation, match="denominator"), conn.transaction():
        load(conn, changed)
    assert conn.execute("SELECT count(*) FROM market_insights").fetchone()[0] == 2
    assert conn.execute("SELECT count(*) FROM sources WHERE source_id='new_synthetic'").fetchone()[0] == 0
    for row in changed:
        row.update(source_id=rows[0]["source_id"], source_url="https://example.org/other.pdf")
    with pytest.raises(ValueError, match="URL khác"), conn.transaction():
        load(conn, changed)
