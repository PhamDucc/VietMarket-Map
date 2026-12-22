"""Observed cafe listings and a peer comparison. Never use company names as competitor counts."""

from typing import Any


def compare_supply(local: dict[str, Any], wards: list[dict[str, Any]]) -> dict[str, Any]:
    def rate(row: dict[str, Any]) -> float | None:
        if row["confidence"] != "observed" or not row["observed"] or not row["residents"]:
            return None
        return 10000 * row["observed"] / row["residents"]

    values = [v for w in wards if (v := rate(w)) is not None]
    per_capita = rate(local)
    comparison = None
    if per_capita is not None and local in wards and len(values) > 1:
        comparison = {
            "rank_desc": 1 + sum(v > per_capita for v in values),
            "other_tied_areas": values.count(per_capita) - 1,
            "including_selected": len(values),
        }
    return {
        "observed_cafes": local["observed"],
        "per_10k_residents": round(per_capita, 3) if per_capita is not None else None,
        "per_km2": round(local["observed"] / local["area_km2"], 3)
        if local["observed"] and local["area_km2"]
        else None,
        "comparison": comparison,
        "areas_without_cafe_observations": sum(not w["observed"] for w in wards),
        "coverage": "no_cafe_observed"
        if not local["observed"]
        else "partial"
        if per_capita is None
        else "observed",
        "market_share": None,
        "note": "Xếp giảm theo điểm cà phê trên 10.000 dân, chỉ so địa bàn có dân số và có quán ghi nhận. OSM có thể thiếu hoặc trùng. Tên giống nhau chưa xác nhận cùng chuỗi.",
    }
