"""Xếp hạng địa bàn theo trọng số người dùng; tách khỏi công thức (scoring.py) để test riêng."""

from collections.abc import Mapping, Sequence
from typing import Any

from app.repositories import regions as regions_repo
from app.services.scoring import DEFAULT_WEIGHTS, LABELS, SHORT_LABELS, clean_weights, rank_with_sensitivity

DISCLAIMER = "Công thức thử nghiệm. Cạnh tranh càng cao, điểm đóng góp càng giảm. Điểm cao + độ tin cậy thấp nghĩa là cần khảo sát tiếp."
MAX_COMPARE = 5


def rank(weights: Mapping[str, float] | None, codes: Sequence[str] | None = None) -> dict[str, Any]:
    w = clean_weights(weights)
    rows = regions_repo.overview()
    # A missing citywide layer does not establish zero competitors.
    for field in ("n_cafe", "n_transit", "n_education", "n_office"):
        if not any(row[field] for row in rows):
            for row in rows:
                row[field] = None
    results = rank_with_sensitivity(rows, w)
    if codes is not None:
        selected = set(codes)
        results = [row for row in results if row["geo_code"] in selected]
    return {
        "weights": {**DEFAULT_WEIGHTS, **w},
        "labels": LABELS,
        "short_labels": SHORT_LABELS,
        "max_compare": MAX_COMPARE,
        "disclaimer": DISCLAIMER,
        "results": results,
    }
