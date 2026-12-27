"""Generate a bounded workbook or paginated Vietnamese PDF entirely in memory."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import Any, Literal

from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import Field
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from app.services.order_validation import order_validation
from app.services.studio import Comparison, Input, Study, compare, dashboard

# Font đi kèm mã nguồn (giấy phép: DejaVuSans-LICENSE.txt), không phụ thuộc máy chủ có cài hay không
FONT = Path(__file__).resolve().parents[1] / "assets" / "DejaVuSans.ttf"


class Report(Input):
    study: Study
    wards: list[str] = Field(default_factory=list, max_length=126)
    comparison: Comparison | None = None
    format: Literal["pdf", "xlsx"]


Table = list[list[Any]]


def tables(report: Report) -> dict[str, Table]:
    data = dashboard(report.study)
    chosen = set(report.wards)
    if chosen - {r["ward"] for r in data["wards"]}:
        raise HTTPException(422, "Địa bàn không hợp lệ.")
    selected = [r for r in data["wards"] if not chosen or r["ward"] in chosen]
    fields = [
        "ward",
        "name",
        "population",
        "pois",
        "competitors",
        "per_10k",
        "per_km2",
        "signals",
        "demand",
        "orders",
        "with_orders",
    ]
    areas = [
        [
            "Mã",
            "Xã / phường",
            "Dân số",
            "POI",
            "Cùng ngành",
            "/10k dân",
            "/km²",
            "Bổ trợ",
            "Chỉ số",
            "Đơn",
            "Kết hợp",
        ]
    ]
    areas.extend([[r[k] for k in fields] for r in selected])
    result: dict[str, Table] = {"Địa bàn": areas}
    result["Độ nhạy"] = [["Mã", "Địa bàn", "40% dân số", "60% dân số", "80% dân số"]] + [
        [
            r["ward"],
            r["name"],
            (r.get("sensitivity") or {}).get("population_40"),
            r["demand"],
            (r.get("sensitivity") or {}).get("population_80"),
        ]
        for r in selected
    ]
    if report.study.supply != "osm":
        result["Thị trường"] = [
            ["Địa bàn", "Chênh lệch theo dân số", "Nhóm giả định", "Bằng chứng", "Gợi ý"]
        ] + [[r["name"], r["gap"], r["audience"], r["confidence"], r["advice"]] for r in selected]
    if report.comparison:
        plan = report.comparison
        if plan.supply != report.study.supply:
            raise HTTPException(422, "Nguồn cạnh tranh không đồng nhất.")
        if plan.category != report.study.category:
            raise HTTPException(422, "Khác nhóm ngành.")
        site_header: Table = [
            [
                "Địa điểm",
                "Kinh độ",
                "Vĩ độ",
                "Bán kính m",
                "Dân số ước tính",
                "Cùng ngành",
                "/10k dân",
                "Phủ (%)",
            ]
        ]
        result["Mặt bằng"] = site_header + [
            [
                s["name"],
                s["lng"],
                s["lat"],
                plan.radius,
                s["population_estimate"],
                s["competitors"],
                s["per_10k"],
                round(s["area_coverage"] * 100, 1),
            ]
            for s in compare(plan)
        ]
    if data["prices"]:
        result["Giá tham khảo"] = [
            ["Thương hiệu", "Món", "VND", "Dự kiến", "Chênh lệch", "Ngày tra", "Nguồn"]
        ] + [
            [
                x["brand"],
                x["product"],
                x["vnd"],
                report.study.price,
                x["budget_delta_vnd"],
                x["checked_on"],
                x["url"],
            ]
            for g in data["prices"]["groups"]
            for x in g["items"]
        ]
    result["Phương pháp"] = [
        ["Thông tin", "Diễn giải"],
        ["Nguồn cạnh tranh", data.get("supply_label", "OSM")],
        [
            "Chất lượng",
            "Chỉ kết hợp khi có từ hai địa bàn đủ dân số, POI, số đơn và có ít nhất một đơn trong mẫu.",
        ],
        ["Mẫu", f"{len(selected)} / {len(data['wards'])} địa bàn đã nạp. Ngành {report.study.category}."],
        ["Kỳ giao dịch", report.study.period or "Chưa có dữ liệu đơn hàng"],
        [
            "Đầu vào",
            "Dân số quy hoạch Hà Nội 2025 và POI © OpenStreetMap contributors (ODbL). Đơn tổng hợp do người dùng cung cấp.",
        ],
        ["Chỉ số", "60% dân số và 40% POI bổ trợ, chuẩn hóa theo cực đại từng biến trên toàn bộ địa bàn."],
        [
            "Kết hợp",
            "70% chỉ số và 30% số đơn chuẩn hóa theo cực đại trong mẫu tháng. Ô trống là thiếu dữ liệu.",
        ],
        [
            "Giới hạn",
            "POI cùng ngành là dấu hiệu cạnh tranh. Dân số trong bán kính phân bổ theo diện tích. Không phải doanh số.",
        ],
    ]
    validation = order_validation(selected)
    full = data.get("validation") or order_validation(data["wards"])
    full_rho = full["rho"] if full["rho"] is not None else "chưa xác định"
    rho = validation["rho"] if validation["rho"] is not None else "chưa xác định"
    result["Phương pháp"].extend(
        [
            ["Độ nhạy", "Thay trọng số dân số 40%, 60%, 80%. Trọng số còn lại dành cho POI bổ trợ."],
            [
                "Toàn mẫu",
                f"Chỉ số kết hợp dùng toàn mẫu tháng. Có {full['n']} cặp hợp lệ. Spearman = {full_rho}.",
            ],
            [
                "Đối chiếu đơn",
                f"Trong các địa bàn xuất báo cáo có {validation['n']} cặp hợp lệ. Spearman = {rho}.",
            ],
            ["Giới hạn mẫu", validation["note"]],
        ]
    )
    return result


def workbook(tabs: dict[str, Table]) -> bytes:
    buf = BytesIO()
    book = Workbook()
    book.remove(book.active)
    for title, rows in tabs.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
            for cell in sheet[sheet.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
        for col, cell in enumerate(sheet[1], start=1):
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="11594E")
            sheet.column_dimensions[get_column_letter(col)].width = min(
                120, max(14, 3 + max(len(str(r[col - 1])) for r in rows))
            )
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
    book.save(buf)
    return buf.getvalue()


@lru_cache
def font() -> str:
    pdfmetrics.registerFont(TTFont("VietMarket", str(FONT)))
    return "VietMarket"


def pdf(tabs: dict[str, Table]) -> bytes:
    buf = BytesIO()
    face = font()
    width, height = landscape(A4)
    paper = Canvas(buf, pagesize=(width, height))
    paper.setTitle("VietMarket Map | Hà Nội")
    for title, rows in tabs.items():
        widths = [
            max(pdfmetrics.stringWidth(str(r[i]), face, 8) for r in rows) + 14 for i in range(len(rows[0]))
        ]
        scale = (width - 64) / sum(widths)
        for start in range(1, len(rows), 23):
            paper.setFillColorRGB(0.04, 0.25, 0.24)
            paper.setFont(face, 16)
            paper.drawString(32, height - 36, "VietMarket Map    /    Hà Nội    /    " + title)
            for line, values in enumerate([rows[0]] + rows[start : start + 23]):
                y = height - 74 - line * 20
                x = 32.0
                if not line or line % 2 == 0:
                    paper.setFillColorRGB(*((0.05, 0.32, 0.28) if not line else (0.92, 0.96, 0.95)))
                    paper.rect(x, y - 6, width - 64, 20, fill=1, stroke=0)
                paper.setFillColorRGB(*((1.0, 1.0, 1.0) if not line else (0.1, 0.18, 0.23)))
                for w, value in zip(widths, values, strict=True):
                    content = str(value) if value is not None else "—"
                    available = max(1.0, w * scale - 6)
                    size = min(9.0, available * 8 / max(1, pdfmetrics.stringWidth(content, face, 8)))
                    paper.setFont(face, size)
                    paper.drawString(x + 3, y, content)
                    x += w * scale
            paper.setFillColorRGB(0.2, 0.35, 0.35)
            paper.setFont(face, 8)
            paper.drawString(32, 22, "Hà Nội 2025   /   © OpenStreetMap contributors   /   Chỉ số tham khảo")
            paper.drawRightString(width - 32, 22, str(paper.getPageNumber()))
            paper.showPage()
    paper.save()
    return buf.getvalue()
