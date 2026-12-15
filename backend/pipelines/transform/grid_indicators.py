"""Công thức đầu vào theo lưới; chưa tính điểm tổng hợp hoặc phân loại độ tin cậy."""

from typing import Any

METHOD = "grid-inputs-rank-min-v1"
RADIUS = 400
SEARCH_RADIUS = 800


def percentile(values: dict[str, float]) -> dict[str, float]:
    """Hòa hạng dùng thứ hạng thấp nhất; một quan sát nhận 50."""
    ordered = sorted(values.values())
    if len(ordered) == 1:
        return {key: 50.0 for key in values}
    ranks = {value: 100 * ordered.index(value) / (len(ordered) - 1) for value in set(ordered)}
    return {key: ranks[value] for key, value in values.items()}


def calculate(rows: list[dict[str, Any]]) -> None:
    """Gán Q/A/C và lý do thiếu; Q dùng cùng tập ô có đủ ba thành phần."""
    eligible = [r for r in rows if r["pois_complete"] and r["population_cell"] is not None]
    ranks = {
        field: percentile({r["cell_id"]: r[field] for r in eligible})
        for field in ("population_cell", "education_400m", "office_400m")
    }
    for row in rows:
        code = row["cell_id"]
        q = (
            sum(
                weight * ranks[field][code]
                for field, weight in (
                    ("population_cell", 0.5),
                    ("education_400m", 0.25),
                    ("office_400m", 0.25),
                )
            )
            if code in ranks["population_cell"]
            else None
        )
        road, transit = row["nearest_road_m"], row["nearest_transit_m"]
        access = row["nearest_complete"] and road is not None and transit is not None
        row["values"] = {
            "q_raw": q,
            "a_raw": 0.5 * RADIUS / (RADIUS + road) + 0.5 * RADIUS / (RADIUS + transit) if access else None,
            "c_raw": sum(1 / (1 + p["distance_m"] / RADIUS) for p in row["competitors"])
            if row["pois_complete"]
            else None,
            "d_raw": None,
        }
        row["quality"] = {
            "q_raw": "population_missing"
            if row["population_cell"] is None
            else "poi_coverage_incomplete"
            if not row["pois_complete"]
            else "singleton_comparison"
            if len(eligible) == 1
            else "complete",
            "a_raw": "search_coverage_incomplete"
            if not row["nearest_complete"]
            else "nearest_not_found_within_800m"
            if not access
            else "complete",
            "c_raw": "complete" if row["pois_complete"] else "poi_coverage_incomplete",
            "d_raw": "not_collected",
        }
        row["q_comparison_size"] = len(eligible)
        row["verified_fraction"] = (
            row["verified_competitors"] / row["competitors_400m"] if row["competitors_400m"] else None
        )
