"""Phiếu thực địa: tạo, đọc lại, bắt lỗi. Dữ liệu ở đây là TỔNG HỢP."""

from datetime import date, timedelta

import pytest
from openpyxl import load_workbook

from pipelines import field_check, field_forms


def points(source: str, n: int) -> list[dict]:
    return [
        dict(id=f"{source}/{i}", name=f"Quán {i}", source=source, x=105.79 + i * 0.001, y=21.03)
        for i in range(n)
    ]


def fill(path, row: int, columns, **values) -> None:
    book = load_workbook(path)
    names = [name for name, _, _ in columns]
    for name, value in values.items():
        book[field_forms.SHEET].cell(row, names.index(name.replace("_", " ")) + 1).value = value
    book.save(path)


def test_sample_is_stable_and_split_by_source():
    pool = points("osm", 40) + points("market", 40) + [dict(points("osm", 1)[0], id="osm/x", name="")]
    first = field_check.sample(pool)
    assert [p["id"] for p in first] == [p["id"] for p in field_check.sample(pool[::-1])]
    assert [sum(p["source"] == s for p in first) for s in ("osm", "market")] == [15, 15]
    assert all(p["name"] for p in first)
    with pytest.raises(SystemExit):
        field_check.sample(points("osm", 40))


def cafe_form(path) -> None:
    rows = [
        [i, 1, "Quán", "Phố Mẫu", "", None, None, None, None, None, source, f"m/{i}"]
        for i, source in enumerate(("OpenStreetMap", "Overture Maps", "OpenStreetMap"), 1)
    ]
    field_forms.write(path, "Thử", field_check.COLUMNS, rows, 0, field_check.GUIDE)


def test_results_are_counted_per_source_and_blank_rows_are_not_guessed(tmp_path):
    path = tmp_path / "phieu.xlsx"
    cafe_form(path)
    fill(path, 3, field_check.COLUMNS, Kết_quả=field_check.OPEN, Ngày_kiểm_tra="26/12/2026")
    fill(path, 4, field_check.COLUMNS, Kết_quả=field_check.CLOSED, Ngày_kiểm_tra=date(2026, 12, 26))
    summary = field_check.load(path)["summary"]
    assert summary["OpenStreetMap"] == dict(sample=2, checked=1, results={field_check.OPEN: 1})
    assert summary["Overture Maps"] == dict(sample=1, checked=1, results={field_check.CLOSED: 1})


def test_every_bad_line_is_reported(tmp_path):
    path = tmp_path / "phieu.xlsx"
    cafe_form(path)
    tomorrow = date.today() + timedelta(days=1)
    fill(path, 3, field_check.COLUMNS, Kết_quả="Chắc còn mở", Ngày_kiểm_tra="26/12/2026")
    fill(path, 4, field_check.COLUMNS, Kết_quả=field_check.OPEN, Ngày_kiểm_tra=tomorrow)
    fill(
        path,
        5,
        field_check.COLUMNS,
        Kết_quả=field_check.OPEN,
        Ngày_kiểm_tra="26/12/2026",
        Ghi_chú="0912345678",
    )
    with pytest.raises(SystemExit) as error:
        field_check.load(path)
    assert all(f"Dòng {n}:" in str(error.value) for n in (3, 4, 5))


def test_filled_form_is_not_overwritten(tmp_path):
    path = tmp_path / "phieu.xlsx"
    cafe_form(path)
    with pytest.raises(SystemExit, match="Đã có"):
        cafe_form(path)
