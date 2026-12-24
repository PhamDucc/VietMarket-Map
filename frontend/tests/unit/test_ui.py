"""Hằng số và bộ lọc giao diện (không cần backend)."""

import pytest

from app.ui import confidence_tone, fmt, status_label


@pytest.mark.parametrize(
    ("value", "digits", "expected"),
    [
        (None, 0, "chưa có"),
        (float("nan"), 0, "chưa có"),
        (1234567, 0, "1.234.567"),
        (1234.56, 1, "1.234,6"),
        (12.0, 1, "12"),
        (0.26, 1, "0,3"),
    ],
)
def test_fmt_vietnamese_numbers(value, digits, expected):
    assert fmt(value, digits) == expected


def test_status_labels():
    assert status_label("modeled") == {"text": "Ước tính", "tone": "warn"}
    assert status_label("observed")["text"] == "Quan sát"
    assert status_label("reference")["text"] == "Tham chiếu"
    assert status_label(None) is None
    assert confidence_tone("cao") == "ok" and confidence_tone("thấp") == "bad"
