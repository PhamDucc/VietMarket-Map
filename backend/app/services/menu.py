"""Public reference prices per listed drink. Size and channel may differ."""

from statistics import median
from typing import Any

HIGHLANDS = "https://www.highlandscoffee.com.vn/vn/ca-phe-truyen-thong.html"
CONG = "https://www.congcaphe.com/thucdon"
MENU = [
    ("milk_coffee", "Highlands", "Phin Sữa Đá", 29000, "https://www.highlandscoffee.com.vn/vn/phin-sua.html"),
    ("milk_coffee", "Cộng", "Nâu lạnh nhỏ", 35000, "https://www.congcaphe.com/product/534/ca-phe-nau"),
    ("black_coffee", "Highlands", "Phin Đen Đá", 29000, HIGHLANDS),
    ("black_coffee", "Cộng", "Đen", 35000, CONG),
    ("milk_coffee_special", "Cộng", "Nâu kem muối", 49000, CONG),
    ("milk_coffee_special", "Highlands", "PhinDi Kem Sữa", 45000, HIGHLANDS),
]


def prices(ceiling: int | None = None) -> dict[str, Any]:
    groups = []
    for key in sorted({row[0] for row in MENU}):
        entries = [dict(brand=b, product=p, vnd=v, url=u) for k, b, p, v, u in MENU if k == key]
        values = [v for family, _, _, v, _ in MENU if family == key]
        groups.append(
            {
                "family": key,
                "items": entries,
                "sample_size": len(values),
                "min_vnd": min(values),
                "median_vnd": median(values),
                "max_vnd": max(values),
                "within_budget": sum(v <= ceiling for v in values) if ceiling is not None else None,
            }
        )
    return {
        "groups": groups,
        "budget_vnd": ceiling,
        "checked_on": "2026-12-22",
        "scope": "brand_menu",
        "note": "Giá niêm yết tham khảo hai chuỗi, có thể khác dung tích, công thức và chi nhánh. Không đại diện cho giá cả phường hoặc mức sẵn lòng trả.",
    }
