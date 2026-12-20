import pytest
from pydantic import ValidationError

from app.services.screening import WEIGHTS, ScreenIn, screen


def row(code, pop, cafe):
    values = {"business": 5, "access": 3.0, "anchors": 4}
    if cafe is not None:
        values["competition"] = cafe
    return {
        "geo_code": code,
        "area_km2": 2,
        "residents": pop,
        "measures": {k: {"value": v} for k, v in values.items()},
    }


def test_reviewed_zero_and_missing_differ():
    rows = [row("a", 100, 0), row("b", 50, 5), row("c", 1000, None)]
    result = screen(rows, ScreenIn())
    a, b, c = result["results"]
    assert result["eligible_count"] == 2
    assert a["score"] == 72.5 and a["score"] == sum(a["contributions"].values())
    assert b["score"] == 27.5
    assert c["score"] is None and c["rank"] is None
    assert screen(rows, ScreenIn(codes=["b"]))["results"] == [b]
    assert screen(rows, ScreenIn(weights={"competition": 0}))["eligible_count"] == 3


@pytest.mark.parametrize(
    "weights",
    [dict.fromkeys(WEIGHTS, 0), {"access": -1}, {"x": 1}, {"anchors": True}, {"business": float("nan")}],
)
def test_bad_weights(weights):
    with pytest.raises(ValidationError):
        ScreenIn(weights=weights)
