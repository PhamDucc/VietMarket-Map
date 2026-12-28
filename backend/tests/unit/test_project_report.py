"""Số và khoảng cách trong báo cáo dự án."""

import pytest

from app.services.project_report import distance, num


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
