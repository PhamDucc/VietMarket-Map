"""Keep registration-based industry evidence separate from keyword hints."""

import re
from typing import Any

from app.db.session import query
from app.repositories.company_index import DIRECTORY
from app.services.address_parts import fold

TOKENS = {
    "Đồ uống": ("cà phê", "cafe", "coffee", "trà sữa"),
    "Ăn uống": ("nhà hàng", "dịch vụ ăn uống", "ẩm thực", "suất ăn"),
    "Giáo dục": ("giáo dục", "trường mầm non", "trung tâm ngoại ngữ"),
    "Y tế": ("phòng khám", "bệnh viện", "nha khoa"),
    "Vận tải": ("vận tải", "logistics", "giao nhận hàng hóa"),
    "Công nghệ thông tin": ("phần mềm", "công nghệ thông tin"),
    "Bất động sản": ("bất động sản", "địa ốc"),
    "Xây dựng": ("xây dựng", "thi công công trình"),
    "Du lịch": ("du lịch", "lữ hành"),
    "Lưu trú": ("khách sạn", "dịch vụ lưu trú"),
    "Dược phẩm": ("dược phẩm", "nhà thuốc", "dược liệu", "pharmaceutical"),
    "Thực phẩm": ("thực phẩm", "chế biến thịt", "bánh kẹo", "thủy sản"),
    "Nông nghiệp": ("nông nghiệp", "nông sản", "chăn nuôi", "giống cây trồng", "phân bón"),
    "Truyền thông và quảng cáo": ("truyền thông", "quảng cáo", "tổ chức sự kiện", "digital marketing"),
    "In ấn và bao bì": ("in ấn", "bao bì", "in offset", "in kỹ thuật số"),
    "Tư vấn pháp lý": ("công ty luật", "văn phòng luật sư", "dịch vụ pháp lý", "văn phòng công chứng"),
    "Kế toán và kiểm toán": ("kế toán", "kiểm toán", "đại lý thuế", "tư vấn thuế"),
    "Bảo hiểm": ("bảo hiểm", "đại lý bảo hiểm"),
    "Tài chính": ("tài chính", "ngân hàng thương mại", "chứng khoán"),
    "Kiến trúc và nội thất": ("kiến trúc", "nội thất", "ngoại thất"),
    "Điện và cơ khí": ("cơ khí", "cơ điện", "điện lạnh", "điện công nghiệp"),
    "Ô tô": ("ô tô", "phụ tùng ô tô"),
    "Dệt may và thời trang": ("dệt may", "may mặc", "thời trang", "đồng phục", "giày dép"),
    "Mỹ phẩm và làm đẹp": ("thẩm mỹ", "mỹ phẩm", "chăm sóc sắc đẹp", "làm đẹp"),
    "Môi trường": ("xử lý chất thải", "vệ sinh môi trường", "xử lý nước thải", "vệ sinh công nghiệp"),
    "An ninh": ("dịch vụ bảo vệ", "dịch vụ vệ sĩ"),
    "Viễn thông": ("viễn thông", "mạng di động"),
    "Xuất nhập khẩu": ("xuất nhập khẩu", "xuất khẩu hàng hóa", "import export"),
    "Bán lẻ": ("siêu thị", "cửa hàng tiện lợi", "bán lẻ"),
    "Năng lượng": ("năng lượng", "điện mặt trời", "xăng dầu"),
    "Nhân sự": ("cung ứng nhân lực", "nguồn nhân lực", "tuyển dụng"),
}
PATTERNS = {
    key: re.compile(r"\b(?:" + "|".join(re.escape(fold(w)) for w in words) + r")\b")
    for key, words in TOKENS.items()
}


def hint(row: dict[str, Any]) -> dict[str, Any] | None:
    if (row.get("industry") or "").strip():
        return None
    if row["variants"] > 1:
        return {"basis": "conflict", "suggestion": None, "evidence": None}
    if row["variants"] == 1:
        return {"basis": "registration", "suggestion": row["label"], "evidence": row["reference_site"]}
    name = fold(row["name"] or "")
    if re.search(r"\b(vat lieu|thiet bi|vat tu|dung cu|may moc)\b", name):
        return None
    found = [(key, m.group()) for key, pattern in PATTERNS.items() if (m := pattern.search(name))]
    if len(found) > 1:
        return {"basis": "keyword_conflict", "suggestion": None, "evidence": [word for _, word in found]}
    if not found:
        return None
    return {"basis": "name_keyword", "suggestion": found[0][0], "evidence": found[0][1]}


def industry_hints(site_id: str | None, limit: int, offset: int) -> dict[str, Any]:
    records = query(
        f"""WITH directory AS ({DIRECTORY}), d AS MATERIALIZED (
        SELECT * FROM directory WHERE NOT shadowed AND review <> 'rejected'
    ), registry AS (
        SELECT registration_code,count(DISTINCT lower(trim(industry))) AS variants,min(trim(industry)) AS label,
               min(site_id) AS reference_site FROM d
        WHERE registration_code <> '' AND trim(industry) <> '' GROUP BY registration_code
    )
    SELECT site_id,name,ward_code,coalesce(variants,0) AS variants,label,reference_site FROM d
    LEFT JOIN registry USING(registration_code)
    WHERE coalesce(trim(industry),'')='' AND (%s::text IS NULL OR site_id=%s)
    ORDER BY CASE WHEN variants=1 THEN 0 WHEN variants IS NULL THEN 1 ELSE 2 END,site_id""",
        (site_id, site_id),
    )
    summary = {"registration": 0, "name_keyword": 0, "conflict": 0, "keyword_conflict": 0, "unknown": 0}
    results = []
    count = 0
    for row in records:
        suggestion = hint(row)
        if not suggestion:
            summary["unknown"] += 1
            continue
        summary[suggestion["basis"]] += 1
        if offset <= count < offset + limit:
            results.append({k: row[k] for k in ("site_id", "name", "ward_code")} | suggestion)
        count += 1
    return {
        "summary": summary,
        "missing": len(records),
        "results": results,
        "has_more": count > offset + limit,
        "note": "Gợi ý để rà soát từ hồ sơ cùng mã đăng ký hoặc từ khóa trong tên. Chưa xác nhận ngành hay đối thủ. Không ghi vào dữ liệu gốc.",
    }
