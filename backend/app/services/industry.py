"""Keep registration-based industry evidence separate from keyword hints."""

import re
from typing import Any

from app.db.session import query
from app.repositories.company_index import DIRECTORY
from app.services.locality import clean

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
}
PATTERNS = {
    key: re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + r")\b") for key, words in TOKENS.items()
}


def hint(row: dict[str, Any]) -> dict[str, Any] | None:
    if row.get("industry"):
        return None
    if row["variants"] > 1:
        return {"basis": "conflict", "suggestion": None, "evidence": None}
    if row["variants"] == 1:
        return {"basis": "registration", "suggestion": row["label"], "evidence": row["reference_site"]}
    name = clean(row["name"])
    found = [(key, m.group()) for key, pattern in PATTERNS.items() if (m := pattern.search(name))]
    if len(found) != 1:
        return None
    return {"basis": "name_keyword", "suggestion": found[0][0], "evidence": found[0][1]}


def industry_hints(site_id: str | None, limit: int, offset: int) -> dict[str, Any]:
    records = query(
        f"""WITH directory AS ({DIRECTORY}), d AS MATERIALIZED (
        SELECT * FROM directory WHERE NOT shadowed AND review <> 'rejected'
    ), registry AS (
        SELECT registration_code,count(DISTINCT trim(industry)) AS variants,min(trim(industry)) AS label,
               min(site_id) AS reference_site FROM d
        WHERE registration_code <> '' AND trim(industry) <> '' GROUP BY registration_code
    )
    SELECT site_id,name,ward_code,coalesce(variants,0) AS variants,label,reference_site FROM d
    LEFT JOIN registry USING(registration_code)
    WHERE coalesce(trim(industry),'')='' AND (%s::text IS NULL OR site_id=%s)
    ORDER BY variants DESC NULLS LAST,site_id""",
        (site_id, site_id),
    )
    summary = {"registration": 0, "name_keyword": 0, "conflict": 0, "unknown": 0}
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
