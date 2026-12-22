"""Public reference prices per listed drink. Size and channel may differ."""

from statistics import median
from typing import Any

HIGHLANDS = "https://www.highlandscoffee.com.vn/vn/ca-phe-truyen-thong.html"
CONG = "https://www.congcaphe.com/thucdon"
AHA = "https://menu.ahacafe.vn/"
HOUSE = "https://info.thecoffeehouse.com/collections/ca-phe-viet-nam"
LEGEND = "https://trungnguyenlegendcafe.net/product/"
CHECKED_ON = "2026-12-22"
MENU = [
    ("black_coffee", "AHA", "Cà phê đen", 33000, AHA),
    ("milk_coffee", "AHA", "Cà phê sữa", 35000, AHA),
    ("bac_xiu", "AHA", "Bạc xỉu", 40000, AHA),
    ("black_coffee", "The Coffee House", "Cà Phê Đen Đá", 39000, HOUSE),
    ("milk_coffee", "The Coffee House", "Cà Phê Sữa Đá", 39000, HOUSE),
    ("bac_xiu", "The Coffee House", "Bạc Xỉu", 39000, HOUSE),
    ("milk_coffee", "Trung Nguyên Legend", "Express Sữa (Đá)", 49000, LEGEND + "express-sua-da/"),
    (
        "milk_coffee_special",
        "Trung Nguyên Legend",
        "Legend Cà Phê Sữa Đá (12oz)",
        99000,
        LEGEND + "legend-ca-phe-sua-da-3/",
    ),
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
        entries = [
            dict(
                brand=b,
                product=p,
                vnd=v,
                url=u,
                checked_on=CHECKED_ON,
                budget_delta_vnd=v - ceiling if ceiling is not None else None,
            )
            for k, b, p, v, u in MENU
            if k == key
        ]
        entries.sort(key=lambda item: (item["vnd"], item["brand"]))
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
        "checked_on": CHECKED_ON,
        "brands": sorted({r[1] for r in MENU}),
        "listings": len(MENU),
        "currency": "VND",
        "price_bands": [
            {
                "min_inclusive": lo,
                "max_exclusive": hi,
                "listings": sum(v >= lo and (hi is None or v < hi) for _, _, _, v, _ in MENU),
            }
            for lo, hi in [(0, 35000), (35000, 50000), (50000, None)]
        ],
        "scope": "brand_menu",
        "note": "Giá tham khảo theo thực đơn chuỗi, có thể khác dung tích, công thức và chi nhánh. Khoảng giá do nhóm chọn để so sánh. Chưa có dữ liệu về mức sẵn lòng trả.",
    }
