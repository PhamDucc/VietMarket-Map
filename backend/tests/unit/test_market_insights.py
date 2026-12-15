"""Thống kê nguồn thứ cấp phải có kỳ/trang, đúng đơn vị và không bịa mẫu số."""

import hashlib
import json
from decimal import Decimal

import pytest

from pipelines.extract.market_reports import CATALOG, read
from pipelines.transform.market_insights import normalize


def catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def test_curated_units_values_scopes_and_denominators():
    rows = normalize(catalog(), {"raw_sha256": "synthetic"})
    assert len(rows) == 8
    values = {(r["indicator_id"], r["segment"]): r for r in rows}
    guest = values[("average_spending_per_guest", "all")]
    assert guest["value"] == Decimal(63000) and guest["unit"] == "VND/khách/lượt"
    assert values[("order_pattern_share", "drink_and_food")]["value"] == Decimal("18.5")
    assert all(r["study_sample_size"] == 200 and r["denominator"] is None for r in rows)
    assert all(r["geography_scope"] == "Hà Nội và TP.HCM" for r in rows)
    assert all(r["metadata"]["local_survey"] is False for r in rows)


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_page", "43"),
        ("source_page", "0"),
        ("source_page", ""),
        ("value", "NaN"),
        ("value", "Infinity"),
        ("value", "-1"),
        ("value", True),
        ("unit", "VND/ly"),
        ("denominator", 0),
        ("denominator", True),
        ("indicator_id", "d_raw"),
    ],
)
def test_invalid_metric_rejected(field, value):
    data = catalog()
    data["insights"][0][field] = value
    with pytest.raises(ValueError):
        normalize(data, {})


def test_percent_missing_duplicate_and_unknown_study_size():
    data = catalog()
    data["insights"][4]["value"] = "100.01"
    with pytest.raises(ValueError, match="miền"):
        normalize(data, {})
    data["insights"][4]["value"] = None
    with pytest.raises(ValueError, match="missing_reason"):
        normalize(data, {})
    data["insights"][4]["metadata"]["missing_reason"] = "Nguồn không công bố"
    data["study_sample_size"] = None
    rows = normalize(data, {})
    assert rows[4]["value"] is None and rows[4]["study_sample_size"] is None
    data["insights"].append(data["insights"][0])
    with pytest.raises(ValueError, match="Trùng"):
        normalize(data, {})


def test_source_page_period_and_sample_required():
    for field, value in (
        ("source_url", "http://example.org"),
        ("period", "2026-13"),
        ("study_sample_size", 0),
        ("page_count", None),
        ("method", ""),
    ):
        data = catalog()
        data[field] = value
        with pytest.raises(ValueError):
            normalize(data, {})


def test_pdf_checksum_and_containment(tmp_path):
    # Nội dung tổng hợp kiểm tra byte/checksum, không giả làm tài liệu nghiên cứu thật.
    raw = tmp_path / "synthetic.pdf"
    raw.write_bytes(b"%PDF-synthetic-test")
    data = {"raw_file": raw.name, "sha256": hashlib.sha256(raw.read_bytes()).hexdigest()}
    index = tmp_path / "catalog.json"
    index.write_text(json.dumps(data), encoding="utf-8")
    _, provenance = read(index, tmp_path)
    assert provenance["raw_sha256"] == data["sha256"]
    raw.write_bytes(b"%PDF-changed")
    with pytest.raises(ValueError, match="khác bản"):
        read(index, tmp_path)
    data["raw_file"] = "../outside.pdf"
    index.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="tên tệp"):
        read(index, tmp_path)
