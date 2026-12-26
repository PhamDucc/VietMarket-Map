"""Kiểm định độ ổn định thứ hạng khi biến thiên tương đối từng trọng số ±20%."""

from collections.abc import Mapping, Sequence
from typing import Any

from app.services.scoring import ALL_INDICATORS, Area, raw_indicators, resolve_weights, score_all

TOP_K = 5
DELTA_PCT = 20


def _scenario_entry(
    scenario_id: str,
    indicator: str | None,
    delta_pct: int,
    weights: Mapping[str, float],
    active_keys: Sequence[str],
) -> dict[str, Any]:
    return {
        "id": scenario_id,
        "indicator": indicator,
        "delta_pct": delta_pct,
        "weights": {key: round(weights[key], 4) for key in active_keys},
    }


def weight_stability(areas: Sequence[Area], weights: Mapping[str, float] | None = None) -> dict[str, Any]:
    """Đánh giá độ ổn định top K khi tăng/giảm tương đối 20% từng trọng số có hiệu lực."""
    base_w = resolve_weights(weights)
    if sum(base_w.values()) > 1e307:
        # Keep the ratios while reserving headroom for +20% scenarios.
        base_w = {key: value / 10 for key, value in base_w.items()}
    items = tuple(areas)
    if not items:
        return {"eligible": 0, "scenarios": [], "top_k": 0, "stable_count": 0, "rows": []}

    raw = {a["geo_code"]: raw_indicators(a) for a in items}
    if len(raw) != len(items):
        raise ValueError("Trùng mã địa bàn geo_code.")

    base_scored = score_all(items, base_w)
    eligible_rows = [row for row in base_scored if row["eligible"]]
    eligible = len(eligible_rows)
    if eligible == 0:
        return {"eligible": 0, "scenarios": [], "top_k": 0, "stable_count": 0, "rows": []}

    requested_keys = [key for key in ALL_INDICATORS if base_w[key] > 0]
    other_active = [key for key in requested_keys if key != "demand"]
    no_demand = (
        ("demand" in requested_keys) and bool(other_active) and all(raw[c]["demand"] is None for c in raw)
    )
    active_keys = other_active if no_demand else requested_keys

    top_k = min(TOP_K, eligible)
    scenarios = [_scenario_entry("base", None, 0, base_w, active_keys)]
    ranks = {row["geo_code"]: [row["rank"]] for row in eligible_rows}

    for key in active_keys:
        for delta_pct in (-DELTA_PCT, DELTA_PCT):
            factor = 1.0 + delta_pct / 100.0
            perturbed = {**base_w, key: base_w[key] * factor}
            suffix = "plus" if delta_pct > 0 else "minus"
            scenarios.append(
                _scenario_entry(f"{key}_{suffix}_{abs(delta_pct)}", key, delta_pct, perturbed, active_keys)
            )
            for row in score_all(items, perturbed):
                if row["eligible"]:
                    ranks[row["geo_code"]].append(row["rank"])

    rows = [
        {
            "geo_code": row["geo_code"],
            "name": row["name"],
            "rank": row["rank"],
            "best": min(history),
            "worst": max(history),
            "top_hits": sum(pos <= top_k for pos in history),
        }
        for row in eligible_rows
        for history in (ranks[row["geo_code"]],)
    ]
    total_scenarios = len(scenarios)
    stable_count = sum(row["top_hits"] == total_scenarios for row in rows)
    return {
        "eligible": eligible,
        "scenarios": scenarios,
        "top_k": top_k,
        "stable_count": stable_count,
        "rows": rows,
    }
