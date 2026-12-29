"""Bước Chọn: nhóm khách và ngân sách một ly dẫn tới vài phường nên xem trước.

Nhu cầu, mong muốn của từng nhóm là giả định từ nguồn thứ cấp. Ngân sách chỉ dùng để đối chiếu với thực đơn
công khai của các chuỗi, không làm đổi thứ hạng của phường.
"""

from statistics import median
from typing import Any

from fastapi import HTTPException

from app.services.coffee_cache import snapshot
from app.services.menu import CHECKED_ON, MENU
from app.services.ranking import MAX_COMPARE
from pipelines.customer_choices import WEIGHTS, choices
from pipelines.customer_personas import profiles

KIND = "Phường"  # xã và phường xếp riêng vì mật độ rất khác nhau
MIDDLE = WEIGHTS.index(55)


def persona(group: str) -> dict[str, Any]:
    return next(p for p in profiles({}) if p["key"] == group)


def menu(budget: int) -> dict[str, Any]:
    within = sorted((m for m in MENU if m[3] <= budget), key=lambda m: (m[3], m[1], m[2]))
    return {
        "budget": budget,
        "total": len(MENU),
        "lowest": min(m[3] for m in MENU),
        "checked_on": CHECKED_ON,
        "items": [{"brand": b, "item": n, "amount": v, "url": u} for _, b, n, v, u in within],
    }


def shortlist(wards: list[dict[str, Any]], group: str, ward: str) -> dict[str, Any]:
    """Các phường đứng đầu cho nhóm khách; kèm phường được hỏi nếu nó không nằm trong nhóm đầu."""
    ranked = sorted(choices(wards)["groups"][KIND][group], key=lambda r: (r["ranks"][MIDDLE], r["code"]))
    rows = [
        {
            "geo_code": r["code"],
            "name": r["name"],
            "rank": r["ranks"][MIDDLE],
            "best": min(r["ranks"]),
            "worst": max(r["ranks"]),
            "access": r["access"],
            "cafes": r["count"],
            "supply": r["supply"],
        }
        for r in ranked
    ]
    top = rows[:MAX_COMPARE]
    asked = next((r for r in rows[MAX_COMPARE:] if r["geo_code"] == ward), None)
    median_supply = round(median(r["supply"] for r in rows), 1) if rows else None
    return {"total": len(rows), "top": top, "asked": asked, "median_supply": median_supply}


def start(group: str, budget: int, ward: str = "") -> dict[str, Any]:
    try:
        areas = shortlist(snapshot()["wards"], group, ward)
    except HTTPException:  # máy chưa có gói cà phê: vẫn có nhóm khách và giá món
        areas = None
    return {"persona": persona(group), "menu": menu(budget), "areas": areas}
