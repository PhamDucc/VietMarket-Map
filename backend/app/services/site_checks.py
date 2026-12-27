"""Bước Xác minh: những điều cần kiểm tra tại chỗ trước khi thuê, suy ra từ dữ liệu quanh điểm A.

Mỗi mục là một giả thuyết: dữ liệu đang nói gì, và kiểm tra bằng cách nào. Danh sách không kết luận thay
người dùng, không chấm điểm và không dùng giá thuê (hệ thống không có số liệu đủ tin cậy).
"""

import json
from typing import Any

from app.db.session import Row
from app.repositories import site_checks as repo
from app.services.start import persona
from app.services.survey import count_in_polygon

RADIUS = 400
LISTED = 5
RIVALS = {
    "cafe": "quán cà phê",
    "food": "điểm ăn uống",
    "retail": "điểm bán lẻ",
    "finance": "điểm tài chính",
    "health": "điểm y tế",
}
ANCHORS = {"education": "trường học", "office": "văn phòng", "transit": "bến xe, trạm"}
ROADS = {
    "trunk": "trục đường lớn",
    "primary": "trục đường lớn",
    "secondary": "đường phố chính",
    "tertiary": "đường phố nối khu vực",
    "residential": "đường khu dân cư",
    "living_street": "đường khu dân cư",
    "service": "đường nội bộ",
    "footway": "lối đi bộ",
    "path": "lối đi bộ",
    "steps": "bậc thang",
    "pedestrian": "phố đi bộ",
}


def _n(value: float) -> str:
    return f"{round(value):,}".replace(",", ".")


def _nearest(rows: list[Row], limit: int) -> list[dict[str, Any]]:
    return [{"name": r["name"] or "Chưa có tên", "distance_m": round(r["distance"])} for r in rows[:limit]]


def _road(row: Row) -> str:
    kind = ROADS.get(row["highway"].removesuffix("_link"), "loại đường chưa rõ")
    return f"{row['name'] or 'chưa có tên'} ({kind}), cách {_n(row['distance'])} m"


def build(
    places: list[Row],
    roads: list[Row],
    population: float | None,
    category: str,
    group: str | None = None,
    budget: int | None = None,
) -> list[dict[str, Any]]:
    label = RIVALS[category]
    rivals = [p for p in places if p["category"] == category]
    if rivals:
        checked = sum(1 for p in rivals if p["verified"])
        competition = (
            f"Dữ liệu ghi {_n(len(rivals))} {label} trong {RADIUS} m, "
            f"{f'{_n(checked)} điểm' if checked else 'chưa điểm nào'} "
            "được xác minh thực địa. "
            f"Gần nhất cách {_n(rivals[0]['distance'])} m."
        )
    else:
        competition = f"Dữ liệu không ghi {label} nào trong {RADIUS} m. Có thể do thiếu dữ liệu, chưa chắc là chưa có đối thủ."

    anchors = [p for p in places if p["category"] in ANCHORS]
    if anchors:
        counts = [(name, sum(1 for p in anchors if p["category"] == key)) for key, name in ANCHORS.items()]
        found = ", ".join(f"{_n(n)} {name}" for name, n in counts if n)
        customers = f"Trong {RADIUS} m có {found}. Số địa điểm không cho biết số người đi qua."
    else:
        customers = f"Dữ liệu không ghi trường học, văn phòng hay bến xe, trạm nào trong {RADIUS} m."

    residents = (
        "Chưa có dữ liệu dân số cho khu vực này."
        if population is None
        else f"Ước tính {_n(round(population, -2))} người trong {RADIUS} m, do chia đều dân số từng phường theo "
        "diện tích. Thực tế có thể lệch nhiều."
    )

    if roads:
        access = f"Đường gần nhất: {_road(roads[0])}."
        if roads[0]["oneway"] in ("yes", "1", "true", "-1"):
            access += " Dữ liệu ghi là đường một chiều."
        named = next((r for r in roads if r["name"]), None)
        if named and named is not roads[0]:
            access += f" Đường có tên gần nhất: {_road(named)}."
    else:
        access = "Dữ liệu không ghi đường nào trong 200 m."

    # Nhóm khách và ngân sách ở bước Chọn là của cà phê, ngành khác không dùng
    count_group = ask_price = ""
    if category == "cafe" and group:
        p = persona(group)
        moment = p["moment"][0].lower() + p["moment"][1:]
        count_group = f" Đếm riêng nhóm đã chọn ({p['label'].lower()}), giả định hay mua {moment}."
    if category == "cafe" and budget:
        ask_price = f" Ghi giá món cơ bản để so với ngân sách {_n(budget)} đ một ly."

    return [
        {
            "id": "competition",
            "title": "Đối thủ quanh đây có đúng như dữ liệu không?",
            "evidence": competition,
            "how": f"Đi một vòng {RADIUS} m: ghi nơi đang mở, nơi đã đóng và nơi chưa có trong danh sách.{ask_price}",
            "places": _nearest(rivals, LISTED),
        },
        {
            "id": "customers",
            "title": "Có đủ khách đi qua vào giờ bán không?",
            "evidence": customers,
            "how": "Đếm người đi qua trong 15 phút ở đầu giờ sáng, giờ trưa và cuối giờ chiều; làm cả ngày "
            f"thường lẫn cuối tuần.{count_group}",
            "places": _nearest(anchors, 3),
        },
        {
            "id": "residents",
            "title": "Quanh đây có thật sự đông người ở không?",
            "evidence": residents,
            "how": "Xem xung quanh là nhà ở, cơ quan, hồ nước hay đất trống; hỏi người bán hàng gần đó.",
            "places": [],
        },
        {
            "id": "access",
            "title": "Khách có dễ thấy, dễ ghé không?",
            "evidence": access,
            "how": "Xem chiều đi, chỗ dừng xe, vỉa hè, biển cấm theo giờ và biển hiệu có bị che không.",
            "places": [],
        },
        {
            "id": "premises",
            "title": "Mặt bằng có dùng được không?",
            "evidence": "Hệ thống không có dữ liệu về mặt bằng cụ thể ở điểm này.",
            "how": "Xem diện tích, điện, nước, thoát nước, chỗ để xe; hỏi thời hạn thuê và ai có quyền cho thuê.",
            "places": [],
        },
        {
            "id": "permits",
            "title": "Có được phép kinh doanh ở đây không?",
            "evidence": "Hệ thống không có dữ liệu về giấy phép hay quy định riêng của địa chỉ này.",
            "how": "Hỏi UBND phường về đăng ký kinh doanh, điều kiện của ngành hàng và việc dùng vỉa hè.",
            "places": [],
        },
    ]


def checklist(
    lng: float, lat: float, category: str, group: str | None = None, budget: int | None = None
) -> dict[str, Any] | None:
    """None nếu điểm nằm ngoài địa bàn đã nạp."""
    area = repo.catchment(lng, lat, RADIUS)
    if area is None:
        return None
    population = count_in_polygon(json.loads(area))["population_estimate"]
    return {
        "center": [lng, lat],
        "category": category,
        "radius_m": RADIUS,
        "items": build(
            repo.places(lng, lat, RADIUS), repo.roads(lng, lat), population, category, group, budget
        ),
        "note": "Các mục là giả thuyết từ dữ liệu mở, chưa ai xác minh tại chỗ. Khoảng cách tính theo đường thẳng.",
        "attribution": "© OpenStreetMap contributors, ODbL 1.0",
    }
