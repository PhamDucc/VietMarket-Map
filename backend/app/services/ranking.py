"""Xếp hạng địa bàn theo trọng số người dùng; tách khỏi công thức (scoring.py) để test riêng."""

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from app.repositories import regions as regions_repo
from app.services.scoring import (
    DEFAULT_WEIGHTS,
    LABELS,
    PRIORITY_MIN_SCORE,
    SHORT_LABELS,
    clean_weights,
    rank_with_sensitivity,
    scenario_shares,
)
from app.services.weight_stability import weight_stability

DISCLAIMER = "Công thức thử nghiệm. Cạnh tranh càng cao, điểm đóng góp càng giảm. Đối chiếu thêm nguồn thứ cấp khi độ tin cậy thấp."
MAX_COMPARE = 5


def rank(weights: Mapping[str, float] | None, codes: Sequence[str] | None = None) -> dict[str, Any]:
    w = clean_weights(weights)
    rows = [dict(row) for row in regions_repo.overview()]
    for row in rows:
        if row.get("geography_version") == "VN-2025" and row.get("n_cafe") == 0:
            row["n_cafe"] = None
    # A missing citywide layer does not establish zero competitors.
    for field in ("n_cafe", "n_transit", "n_education", "n_office"):
        if not any(row[field] for row in rows):
            for row in rows:
                row[field] = None
    results = rank_with_sensitivity(rows, w)
    stability = weight_stability(rows, w)
    if codes is not None:
        selected = set(codes)
        results = [row for row in results if row["geo_code"] in selected]
        stability["rows"] = [r for r in stability["rows"] if r["geo_code"] in selected]
    groups = Counter(row["status"] for row in results)
    return {
        "weights": {**DEFAULT_WEIGHTS, **w},
        "shares": scenario_shares(rows, w),
        "summary": {"threshold": PRIORITY_MIN_SCORE, **{k: groups[k] for k in ("ahead", "below", "unknown")}},
        "labels": LABELS,
        "short_labels": SHORT_LABELS,
        "max_compare": MAX_COMPARE,
        "disclaimer": DISCLAIMER,
        "results": results,
        "stability": stability,
    }
