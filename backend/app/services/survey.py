"""Đếm vùng vẽ tay và tóm tắt khách hàng; tách khảo sát địa phương khỏi báo cáo thứ cấp."""

import json
from typing import Any

from app.repositories import pois as pois_repo
from app.repositories import stats as stats_repo
from app.repositories import survey as survey_repo

POP_NOTE = "Ước tính theo tỷ lệ diện tích giao với từng phường, không phải số kiểm đếm"
POP_NOTE_MISSING = "; một số phường chưa có dữ liệu dân số nên con số thấp hơn thực tế"
SURVEY_MISSING = "Nhóm chưa thu thập khảo sát khách hàng tại địa bàn; chưa có số liệu để tính chỉ tiêu này."
REFERENCE_NOTE = (
    "Báo cáo bên ngoài chỉ dùng tham khảo theo đúng phạm vi nghiên cứu; "
    "không phải khảo sát hoặc ước lượng riêng cho phường/ô đang chọn. "
    "Các ô dùng chung báo cáo nhận cùng thông tin tham khảo. "
    "Không cộng cỡ mẫu giữa các kỳ, phiên bản hoặc phân nhóm."
)


def summary(geo_code: str) -> dict[str, Any] | None:
    area = survey_repo.get_area(geo_code)
    if area is None:
        return None
    insights = survey_repo.reference_insights()
    return {
        **area,
        "sample_size": 0,
        "insufficient_sample": True,
        "survey_status": "not_collected",
        "d_raw": None,
        "needs": {"purchase_reasons": None, "reason": SURVEY_MISSING},
        "preferences": {
            "preferred_drinks": None,
            "maximum_acceptable_price_vnd": None,
            "reason": SURVEY_MISSING,
        },
        "behavior": {
            "purchases_per_week": None,
            "spending_per_visit_vnd": None,
            "walking_distance_m": None,
            "reason": SURVEY_MISSING,
        },
        "reference_insights": [
            {**row, "observation_status": "secondary_report", "is_local_estimate": False} for row in insights
        ],
        "reference_note": REFERENCE_NOTE
        if insights
        else "Chưa có báo cáo tham khảo được nạp. " + REFERENCE_NOTE,
    }


def count_in_polygon(polygon: dict[str, Any]) -> dict[str, Any]:
    gj = json.dumps(polygon)
    by_cat = {c: 0 for c in pois_repo.CATEGORIES}
    by_cat.update({r["category"]: r["n"] for r in pois_repo.count_in_polygon(gj)})
    pop = stats_repo.population_in_polygon(gj)
    return {
        "counts": by_cat,
        "area_km2": pop["area_km2"] if pop else stats_repo.polygon_area_km2(gj),
        "population_estimate": pop["pop_est"] if pop else None,
        "population_note": POP_NOTE + (POP_NOTE_MISSING if pop and pop["n_missing"] else ""),
        "wards_touched": pop["n_wards"] if pop else 0,
    }
