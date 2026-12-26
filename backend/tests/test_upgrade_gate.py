from typing import Any

import pytest

from pipelines.location_match import Pin
from pipelines.upgrade_gate import evaluate


def _pin(
    rid: str = "p1",
    *,
    layer: str = "base",
    ward: str = "00166",
    xy: Any = (105.79, 21.03),
    score: float = 0.85,
) -> Pin:
    return Pin(
        rid=rid,
        layer=layer,
        name="Mẫu doanh nghiệp",
        address="12 Cầu Giấy, Phường Dịch Vọng, Quận Cầu Giấy",
        ward=ward,
        xy=xy,
        score=score,
        source="© OpenStreetMap contributors",
        license="ODbL 1.0",
    )


@pytest.mark.parametrize("method", ["address", "brand"])
def test_prefer_for_address_and_brand_within_100m(method: str) -> None:
    old = _pin("old", layer="base", xy=(105.79, 21.03))
    new = _pin("new", layer="osm_house", xy=(105.79, 21.03 + 0.0005))

    result = evaluate(old, new, method, True)

    assert result["action"] == "prefer"
    assert result["distance_m"] == 55.36
    assert result["reason"] == "within_threshold"
    assert result["verified"] is False


def test_prefer_at_zero_distance_and_hanoi_bbox_edges() -> None:
    old = _pin("old", xy=(105.0, 20.0))
    new = _pin("new", xy=(105.0, 20.0))

    result = evaluate(old, new, "address", True)

    assert result == {
        "action": "prefer",
        "distance_m": 0.0,
        "reason": "within_threshold",
        "verified": False,
    }


def test_distance_boundary_uses_unrounded_threshold(monkeypatch: pytest.MonkeyPatch) -> None:
    old = _pin("old", xy=(105.79, 21.03))
    near = _pin("near", xy=(105.79, 21.03 + 0.0009))  # 99.65 m
    far = _pin("far", xy=(105.79, 21.03 + 0.00091))  # 100.76 m

    assert evaluate(old, near, "address", True)["action"] == "prefer"
    far_result = evaluate(old, far, "address", True)
    assert far_result["action"] == "review"
    assert far_result["reason"] == "distance_exceeded"
    assert far_result["distance_m"] == 100.76
    assert far_result["verified"] is False

    monkeypatch.setattr("pipelines.upgrade_gate.meters", lambda _a, _b: 100.0)
    exact = evaluate(old, near, "brand", True)
    assert exact == {
        "action": "prefer",
        "distance_m": 100.0,
        "reason": "within_threshold",
        "verified": False,
    }

    # 100.004 m exceeds 100 m even though it rounds to 100.0.
    monkeypatch.setattr("pipelines.upgrade_gate.meters", lambda _a, _b: 100.004)
    tiny_over = evaluate(old, near, "brand", True)
    assert tiny_over == {
        "action": "review",
        "distance_m": 100.0,
        "reason": "distance_exceeded",
        "verified": False,
    }


def test_review_on_ward_mismatch_even_when_close() -> None:
    old = _pin("old", ward="00166", xy=(105.79, 21.03))
    new = _pin("new", ward="00167", xy=(105.79, 21.0301))

    result = evaluate(old, new, "address", True)

    assert result["action"] == "review"
    assert result["reason"] == "ward_mismatch"
    assert result["distance_m"] == 11.07
    assert result["verified"] is False

    far_other_ward = _pin("far", ward="00167", xy=(105.81, 21.03))
    far_result = evaluate(old, far_other_ward, "brand", True)
    assert far_result["action"] == "review"
    assert far_result["reason"] == "ward_mismatch"
    assert far_result["verified"] is False


@pytest.mark.parametrize(
    "method",
    [
        "building",
        "slash",
        "interpolation",
        "lane",
        "corridor",
        "nearby",
        "junction",
        "bracket",
        "village",
        "consensus",
        "unit",
        "shared",
        "V",
        "verified",
        "ADDRESS",
        "",
    ],
)
def test_keep_on_unsupported_method(method: str) -> None:
    old = _pin("old")
    new = _pin("new")

    result = evaluate(old, new, method, True)

    assert result == {
        "action": "keep",
        "distance_m": 0.0,
        "reason": "unsupported_method",
        "verified": False,
    }


@pytest.mark.parametrize("same_address", [False, 0, 1, "true", None])
def test_keep_when_same_address_is_not_strict_true(same_address: Any) -> None:
    old = _pin("old", ward="00166")
    new = _pin("new", ward="00167", xy=(105.82, 21.03))

    result = evaluate(old, new, "brand", same_address)

    assert result["action"] == "keep"
    assert result["reason"] == "address_not_matched"
    assert result["verified"] is False


@pytest.mark.parametrize(
    "bad_xy",
    [
        (21.03, 105.79),  # swapped lat/lon
        (106.7, 10.8),  # Ho Chi Minh City
        (104.99, 21.03),  # west of Hanoi box
        (107.01, 21.03),  # east of Hanoi box
        (105.79, 19.99),  # south of Hanoi box
        (105.79, 22.01),  # north of Hanoi box
    ],
)
def test_keep_when_either_point_outside_hanoi(bad_xy: tuple[float, float]) -> None:
    valid = _pin("valid", xy=(105.79, 21.03))
    outside = _pin("outside", xy=bad_xy)

    for left, right in ((valid, outside), (outside, valid)):
        result = evaluate(left, right, "address", True)
        assert result == {
            "action": "keep",
            "distance_m": None,
            "reason": "outside_hanoi",
            "verified": False,
        }


@pytest.mark.parametrize(
    "bad_xy",
    [
        (float("nan"), 21.03),
        (105.79, float("inf")),
        (float("-inf"), 21.03),
        (True, 21.03),
        (105.79, None),
        (105.79,),
        "105.79,21.03",
        None,
    ],
)
def test_keep_on_invalid_coordinates(bad_xy: Any) -> None:
    valid = _pin("valid", xy=(105.79, 21.03))
    broken = _pin("broken", xy=bad_xy)

    for left, right in ((valid, broken), (broken, valid)):
        result = evaluate(left, right, "brand", True)
        assert result == {
            "action": "keep",
            "distance_m": None,
            "reason": "invalid_coordinates",
            "verified": False,
        }


def test_keep_on_missing_ward_or_invalid_pin() -> None:
    valid = _pin("valid", ward="00166")
    blank_ward = _pin("blank", ward="   ")

    for left, right in ((valid, blank_ward), (blank_ward, valid)):
        result = evaluate(left, right, "address", True)
        assert result == {
            "action": "keep",
            "distance_m": 0.0,
            "reason": "missing_ward",
            "verified": False,
        }

    bad_pin: Any = {"ward": "00166", "xy": (105.79, 21.03)}
    assert evaluate(bad_pin, valid, "address", True) == {
        "action": "keep",
        "distance_m": None,
        "reason": "invalid_pin",
        "verified": False,
    }
    assert evaluate(valid, bad_pin, "address", True) == {
        "action": "keep",
        "distance_m": None,
        "reason": "invalid_pin",
        "verified": False,
    }
