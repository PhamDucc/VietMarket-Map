"""Xếp hạng địa bàn theo trọng số người dùng; tách khỏi công thức (scoring.py) để test riêng."""

from collections.abc import Mapping, Sequence
from typing import Any

from app.repositories import regions as regions_repo
from app.services.scoring import DEFAULT_WEIGHTS, LABELS, SHORT_LABELS, clean_weights, rank_with_sensitivity

DISCLAIMER = (
    "Công thức thử nghiệm, chưa được xác thực. Điểm cao + độ tin cậy thấp nghĩa là cần khảo sát tiếp."
)
MAX_COMPARE = 5


def rank(weights: Mapping[str, float] | None, codes: Sequence[str] | None = None) -> dict[str, Any]:
    w = clean_weights(weights)
    rows = regions_repo.overview(codes)
    return {
        "weights": {**DEFAULT_WEIGHTS, **w},
        "labels": LABELS,
        "short_labels": SHORT_LABELS,
        "max_compare": MAX_COMPARE,
        "disclaimer": DISCLAIMER,
        "results": rank_with_sensitivity(rows, w) if rows else [],
    }
