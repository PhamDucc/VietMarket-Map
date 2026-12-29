"""Comparable metrics and explicit limitations, never a prediction of actual sales."""

from typing import Any

from app.services.supply import businesses


def insights(rows: list[dict[str, Any]]) -> None:
    index = businesses()
    pop = sum(r["population"] or 0 for r in rows if r["population"] and r["pois"])
    rate = sum(r["competitors"] or 0 for r in rows if r["population"] and r["pois"]) / pop if pop else None
    for r in rows:
        p = r["population"]
        gap = (
            round(p * rate - r["competitors"], 1)
            if p and rate is not None and r["pois"] and r["competitors"]
            else None
        )
        business = index[0].get(r["ward"], {}) if index else None
        seg = r["segments"]
        group = max(seg, key=seg.get) if any(seg.values()) else None
        r.update(
            outlets=business,
            gap=gap,
            opportunity=round(r["demand"] / (1 + r["per_10k"]), 2)
            if r["demand"] is not None and r["per_10k"] is not None
            else None,
            audience=group,
            density=round(p / r["area_km2"]) if p and r["area_km2"] else None,
            outlets_per_10k=round(10000 * sum(business.values()) / p, 2)
            if p and business is not None
            else None,
            confidence="Thiếu tín hiệu"
            if not group or gap is None
            else "Có đơn tổng hợp"
            if r["orders"] is not None
            else "Chỉ báo gián tiếp",
            advice="Chưa đủ bằng chứng"
            if gap is None or not group
            else "Ưu tiên so sánh mặt bằng"
            if gap > 0 and (r["demand"] or 0) >= 50
            else "Kiểm tra khả năng khác biệt hóa"
            if gap <= 0
            else "Đối chiếu thêm mức tiếp cận",
        )
