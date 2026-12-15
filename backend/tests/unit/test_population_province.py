"""Mã tỉnh, thập phân, đơn vị và kỳ được kiểm tra trước khi ghi DB."""

import csv
from decimal import Decimal
from zipfile import ZipFile

import pytest

from pipelines.extract.population_province import FIELDS, export_template, read_csv, read_nso_xlsx, validate
from pipelines.load.admin_boundaries import GEOGRAPHY_VERSION


def province_row(code="01", period="2025", value="1.25", unit="nghìn người"):
    return dict(
        geo_code=code,
        period=period,
        population=value,
        unit=unit,
        source_id="test_province",
        source_url="https://example.org/statistics",
        geography_version=GEOGRAPHY_VERSION,
        source_note="TỔNG HỢP ĐỂ TEST",
    )


def test_decimal_units_zero_and_bom(tmp_path):
    path = tmp_path / "population.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows([province_row(), province_row("04", value="0")])
    rows = read_csv(path)
    assert rows[0]["geo_code"] == "01" and rows[0]["value"] == Decimal("1250")
    assert rows[1]["value"] == 0
    assert validate([province_row(value="1.25", unit="người")])[0]["value"] == Decimal("1.25")


@pytest.mark.parametrize(
    "field,value",
    [
        ("geo_code", "1"),
        ("geo_code", "VN"),
        ("population", "NaN"),
        ("population", "-1"),
        ("population", "1,234"),
        ("period", "2025/2026"),
        ("unit", "triệu người"),
        ("source_url", ""),
        ("source_url", "file:///private"),
        ("geography_version", "old"),
        ("source_id", "demo"),
    ],
)
def test_bad_rows_include_line_number(field, value):
    row = province_row()
    row[field] = value
    with pytest.raises(ValueError, match="Dòng 2"):
        validate([row])


def test_duplicates_and_mixed_period_units_rejected():
    with pytest.raises(ValueError, match="trùng"):
        validate([province_row(), province_row()])
    with pytest.raises(ValueError, match="không trộn"):
        validate([province_row(), province_row("04", "2026")])
    with pytest.raises(ValueError, match="không trộn"):
        validate([province_row(), province_row("04", unit="người")])


def test_template_keeps_all_34_string_codes(tmp_path):
    path = tmp_path / "template.csv"
    export_template(path)
    with path.open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 34 and rows[0]["geo_code"] == "01"
    assert all(r["population"] == "" for r in rows)


def test_xlsx_layout_and_exclusion_of_region_totals(tmp_path):
    path = tmp_path / "nso.xlsx"
    xml = """<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>
      <row><c r="B3"><v>2025</v></c></row>
      <row><c r="B4" t="inlineStr"><is><t>Dân số trung bình (Nghìn người)</t></is></c></row>
      <row><c r="A5" t="inlineStr"><is><t>CẢ NƯỚC</t></is></c><c r="B5"><v>9</v></c></row>
      <row><c r="A6" t="inlineStr"><is><t>Đồng bằng sông Hồng</t></is></c><c r="B6"><v>8</v></c></row>
      <row><c r="A7" t="inlineStr"><is><t>Hà Nội</t></is></c><c r="B7"><v>1.25</v></c></row>
      </sheetData></worksheet>"""
    with ZipFile(path, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", xml)
    rows, report = read_nso_xlsx(path)
    assert len(rows) == 1 and rows[0]["value"] == 1250
    assert report["excluded_regions"] == ["Đồng bằng sông Hồng"]
    assert report["published_national_population"] == "9000"
    with ZipFile(path, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", xml.replace("Nghìn người", "Người"))
    with pytest.raises(ValueError, match="cấu trúc"):
        read_nso_xlsx(path)
