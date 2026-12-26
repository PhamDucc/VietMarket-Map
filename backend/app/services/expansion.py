"""Independent reference layers. These observations never mutate the registry or OSM scores."""

import unicodedata

from pipelines.load.common import DATA_DIR

INDEX = DATA_DIR / "processed" / "market_expansion.sqlite"
LAYERS = {
    "business": "Doanh nghiệp và dịch vụ",
    "food": "Ăn uống và đồ uống",
    "retail": "Bán lẻ và tiện ích",
    "residential": "Nhà ở",
    "offices": "Tòa nhà văn phòng",
    "education": "Giáo dục",
    "health": "Y tế",
    "access": "Giao thông và công cộng",
    "rent": "Giá chào thuê",
    "sale": "Giá rao bán",
    "economy": "Kinh tế cấp thành phố",
    "address": "Địa chỉ tham khảo",
}


def fold(value: str) -> str:
    text = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
    return " ".join("".join(ch for ch in text if not unicodedata.combining(ch)).split())
