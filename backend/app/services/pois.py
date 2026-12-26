from typing import Any

from app.repositories import layers
from app.repositories import pois as repo

CATEGORIES = (*repo.CATEGORIES, "health", "finance", "food", "retail", "market")


class BadRequest(ValueError):
    """Tham số không hợp lệ; endpoint đổi thành lỗi 400."""


def parse_bbox(bbox: str | None) -> tuple[float, float, float, float] | None:
    if not bbox:
        return None
    try:
        w, s, e, n = (float(x) for x in bbox.split(","))
    except ValueError as exc:
        raise BadRequest("bbox phải dạng west,south,east,north") from exc
    if not -180 <= w < e <= 180 or not -90 <= s < n <= 90:
        raise BadRequest("Invalid bbox coordinates")
    return (w, s, e, n)


def parse_categories(category: str | None) -> list[str] | None:
    if not category:
        return None
    return [c for c in category.split(",") if c in CATEGORIES]


def feature_collection(
    bbox: str | None,
    category: str | None,
    limit: int,
    offset: int = 0,
    ward: str | None = None,
    q: str | None = None,
    hanoi_only: bool = False,
) -> dict[str, Any]:
    return layers.layer(
        "pois", parse_bbox(bbox), ward, q, parse_categories(category), limit, offset, hanoi_only=hanoi_only
    )
