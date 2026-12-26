"""Labels for the most common food service subtypes."""


def food_label(subtype: str) -> str:
    return {
        "cafe": "Cà phê",
        "coffee_shop": "Cà phê",
        "restaurant": "Nhà hàng",
        "bakery": "Tiệm bánh",
        "fast_food": "Đồ ăn nhanh",
    }.get(subtype, "Ăn uống")
