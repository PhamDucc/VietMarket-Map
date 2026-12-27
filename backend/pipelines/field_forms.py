"""Phần dùng chung cho các phiếu Excel điền tay: tạo tệp, đọc lại, kiểm tra ô."""

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.page import PageMargins

from pipelines.load.common import DATA_DIR
from pipelines.market_expansion import CONTACT

FOLDER = DATA_DIR / "exports/thuc_dia"
SHEET = "Phiếu"
THIN = Side(style="thin", color="B9C4BC")
# (tiêu đề, độ rộng, danh sách lựa chọn hoặc None)
Column = tuple[str, float, Sequence[str] | None]


class FormError(SystemExit):
    """Dừng lại và nêu mọi dòng sai, chưa ghi gì."""


def write(
    path: Path, title: str, columns: Sequence[Column], rows: list[list[Any]], blank: int, guide: list[str]
):
    """Ghi phiếu khổ A4 ngang. Cột có ô trống để điền được tô nền; không ghi đè phiếu đã có."""
    if path.exists():
        raise SystemExit(f"Đã có {path}. Đổi tên hoặc chuyển tệp đó đi trước khi tạo phiếu mới.")
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = SHEET
    sheet.append([title])
    sheet["A1"].font = Font(bold=True, size=14)
    sheet.append([name for name, _, _ in columns])
    for row in rows:
        sheet.append(row)
    last = 2 + len(rows) + blank
    for i, (_, width, choices) in enumerate(columns, 1):
        letter = get_column_letter(i)
        sheet.column_dimensions[letter].width = width
        head = sheet.cell(2, i)
        head.font = Font(bold=True, color="FFFFFF")
        head.fill = PatternFill("solid", fgColor="285A4D")
        for r in range(2, last + 1):
            cell = sheet.cell(r, i)
            cell.alignment = Alignment(wrap_text=True, vertical="center")
            cell.border = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
            if str(cell.value).startswith("=HYPERLINK"):
                cell.font = Font(color="1F4F86", underline="single")
            if r > 2 and cell.value is None:
                cell.fill = PatternFill("solid", fgColor="FBF7E6")
        if choices:
            rule = DataValidation(type="list", formula1='"' + ",".join(choices) + '"', allow_blank=True)
            rule.error = "Chọn một giá trị trong danh sách"
            sheet.add_data_validation(rule)
            rule.add(f"{letter}3:{letter}{last}")
    for r in range(2, last + 1):
        sheet.row_dimensions[r].height = 29
    sheet.freeze_panes = "A3"
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = 9
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_margins = PageMargins(left=0.3, right=0.3, top=0.4, bottom=0.4)
    sheet.print_title_rows = "2:2"
    notes = book.create_sheet("Hướng dẫn")
    notes.column_dimensions["A"].width = 85
    for line in guide:
        notes.append([line])
        notes.cell(notes.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")
        notes.row_dimensions[notes.max_row].height = 16 * (1 + len(line) // 80)
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def read(path: Path, columns: Sequence[Column]) -> list[tuple[int, dict[str, Any]]]:
    """[(số dòng trong Excel, {tiêu đề: giá trị})], bỏ các dòng trống."""
    sheet = load_workbook(path, data_only=True)[SHEET]
    names = [name for name, _, _ in columns]
    if [sheet.cell(2, i).value for i in range(1, len(names) + 1)] != names:
        raise FormError("Hàng tiêu đề đã bị sửa. Giữ nguyên các cột của phiếu gốc.")
    found = []
    for number, cells in enumerate(sheet.iter_rows(min_row=3, max_col=len(names), values_only=True), 3):
        row = {k: v.strip() if isinstance(v, str) else v for k, v in zip(names, cells, strict=True)}
        if any(v not in (None, "") for v in row.values()):
            found.append((number, row))
    return found


def day(value: Any) -> date:
    """Ngày dạng Excel hoặc chữ dd/mm/yyyy; không nhận ngày trong tương lai."""
    if isinstance(value, datetime):
        value = value.date()
    elif isinstance(value, str):
        value = datetime.strptime(value, "%d/%m/%Y").date()
    if not isinstance(value, date) or not date(2025, 1, 1) <= value <= date.today():
        raise ValueError("ngày phải có dạng dd/mm/yyyy và không ở tương lai")
    return value


def no_contact(*values: Any) -> None:
    if any(CONTACT.search(str(v or "")) for v in values):
        raise ValueError("có số điện thoại hoặc email, hãy xóa")
