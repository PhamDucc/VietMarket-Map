"""Explicit demand hypotheses. POI counts are contextual signals, not observations about people."""

from app.services.market_area import Category

SECTORS: dict[str, tuple[str, ...]] = {
    "cafe": ("office", "education", "transit"),
    "food": ("office", "market", "education"),
    "retail": ("transit", "office", "education"),
    "market": ("transit", "retail", "food"),
    "finance": ("office", "market", "retail"),
    "education": ("transit", "office"),
    "health": ("transit", "market"),
    "transit": ("education", "office", "market"),
    "office": ("finance", "transit", "food"),
}
SEGMENTS = {
    "office": "Người đi làm",
    "education": "Người học và gia đình",
    "transit": "Khách di chuyển",
    "market": "Khách đi chợ",
    "retail": "Khách mua sắm",
    "food": "Khách ăn uống",
    "finance": "Khách giao dịch",
}


def segments(category: Category, counts: dict[str, int]) -> dict[str, int]:
    return {SEGMENTS[k]: counts.get(k, 0) for k in SECTORS[category]}
