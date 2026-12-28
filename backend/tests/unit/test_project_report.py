"""Số và khoảng cách trong báo cáo dự án."""

import pytest

from app.services.project_report import MAP_HEIGHT, WIDTH, Frame, distance, num


@pytest.mark.parametrize(
    ("value", "digits", "shown"),
    [
        (None, 0, "chưa có dữ liệu"),
        (0, 0, "0"),
        (74516, 0, "74.516"),
        (100, 1, "100"),
        (55.72, 1, "55,7"),
        (1234.5, 1, "1.234,5"),
    ],
)
def test_vietnamese_numbers(value, digits, shown):
    assert num(value, digits) == shown


def test_straight_distance():
    assert distance((105.79, 21.03), (105.79, 21.04)) == pytest.approx(1112, abs=1)


@pytest.mark.parametrize("box", [(105.78, 21.02, 105.80, 21.05), (105.28, 20.56, 106.02, 21.39)])
def test_frame_is_the_web_map_projection(box):
    f = Frame(box)
    assert f.xy((f.lng, f.lat)) == pytest.approx((WIDTH / 2, MAP_HEIGHT / 2))
    west, south, east, north = f.view
    assert west < box[0] and south < box[1] and east > box[2] and north > box[3]
    assert (*f.xy((west, south)), *f.xy((east, north))) == pytest.approx((0, 0, WIDTH, MAP_HEIGHT), abs=1e-6)
    # Tỷ lệ mét khớp khoảng cách thật ở giữa khung
    x1, x2 = f.xy((f.lng, f.lat))[0], f.xy((f.lng + 0.01, f.lat))[0]
    assert (x2 - x1) * f.metres == pytest.approx(distance((f.lng, f.lat), (f.lng + 0.01, f.lat)), rel=0.002)
