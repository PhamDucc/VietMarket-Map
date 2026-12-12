from typing import Any

from app.repositories import pois as repo

CATEGORIES = repo.CATEGORIES


class BadRequest(ValueError):
    """Tham số không hợp lệ; endpoint đổi thành lỗi 400."""


def parse_bbox(bbox: str | None) -> tuple[float, float, float, float] | None:
    if not bbox:
        return None
    try:
        w, s, e, n = (float(x) for x in bbox.split(","))
    except ValueError as exc:
        raise BadRequest("bbox phải dạng west,south,east,north") from exc
    return (w, s, e, n)


def parse_categories(category: str | None) -> list[str] | None:
    if not category:
        return None
    return [c for c in category.split(",") if c in CATEGORIES]


def feature_collection(bbox: str | None, category: str | None, limit: int) -> dict[str, Any]:
    rows = repo.in_bbox(parse_bbox(bbox), parse_categories(category), limit)
    feats = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [r["lng"], r["lat"]]},
            "properties": {
                "id": r["id"],
                "name": r["name"],
                "category": r["category"],
                "verified": r["verified"],
                "source_id": r["source_id"],
            },
        }
        for r in rows
    ]
    return {"type": "FeatureCollection", "features": feats}
