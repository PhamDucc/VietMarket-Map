"""Retail and hospitality are already classified by the source. Preserve its subtypes."""


def retail_label(category: str) -> str:
    return {
        "retail": "Bán lẻ",
        "lifestyle_hospitality": "Tiện ích và lưu trú",
        "market": "Chợ",
        "retail_service_ext": "Dịch vụ bán lẻ",
    }.get(category, "Bán lẻ khác")
