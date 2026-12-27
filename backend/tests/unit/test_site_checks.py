from typing import get_args

from app.schemas.project import CheckId, MapPlan
from app.services.site_checks import build


def place(category, distance, name="Quán", verified=False):
    return {"category": category, "distance": distance, "name": name, "verified": verified}


def items(*args):
    return {i["id"]: i for i in build(*args)}


def test_checklist_quotes_the_data():
    places = [
        place("cafe", 40.4, None),
        place("education", 90),
        place("cafe", 1250, verified=True),
        place("food", 9),
    ]
    roads = [
        {"name": None, "highway": "service", "oneway": "yes", "distance": 3},
        {"name": "Phố Mẫu", "highway": "primary_link", "oneway": None, "distance": 25},
    ]
    got = items(places, roads, 9544.2, "cafe")
    text = got["competition"]["evidence"]
    assert "2 quán cà phê trong 400 m, 1 điểm được xác minh" in text and "cách 40 m" in text
    assert got["competition"]["places"][0] == {"name": "Chưa có tên", "distance_m": 40}
    assert "1 trường học. Số địa điểm" in got["customers"]["evidence"]
    assert "9.500 người" in got["residents"]["evidence"]
    access = got["access"]["evidence"]
    assert "chưa có tên (đường nội bộ), cách 3 m. Dữ liệu ghi là đường một chiều." in access
    assert "Phố Mẫu (trục đường lớn), cách 25 m" in access


def test_missing_data_is_not_read_as_no_competition():
    got = items([], [], None, "food")
    assert "chưa chắc là chưa có đối thủ" in got["competition"]["evidence"]
    assert "Chưa có dữ liệu dân số" in got["residents"]["evidence"]
    assert "không ghi đường nào" in got["access"]["evidence"]
    assert (
        "chưa điểm nào được xác minh"
        in items([place("food", 5)], [], None, "food")["competition"]["evidence"]
    )


def test_customer_choice_shapes_what_to_check():
    got = items([], [], None, "cafe", "office", 35000)
    assert "người làm văn phòng" in got["customers"]["how"] and "trước giờ làm" in got["customers"]["how"]
    assert "35.000 đ" in got["competition"]["how"]
    assert items([], [], None, "food", "office", 35000) == items([], [], None, "food")


def test_projects_accept_every_check():
    ids = [i["id"] for i in build([], [], None, "cafe")]
    assert ids == list(get_args(CheckId))
    weights = {"size": 30, "access": 25, "demand": 25, "competition": 20}
    assert MapPlan(kind="map", weights=weights).checks == {}  # dự án lưu trước khi có bước này vẫn mở được
