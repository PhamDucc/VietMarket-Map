import pytest
from pydantic import ValidationError

from app.services.market_area import CATEGORIES
from app.services.recommendations import DEFAULTS, Recommend, select


def site(i: int, pop: int = 4000, cafes: int = 1):
    counts = dict.fromkeys(CATEGORIES, 0)
    counts.update(cafe=cafes, office=3)
    return {
        "i": i,
        "j": 0,
        "area_coverage": 1.0,
        "population_estimate": pop,
        "counts": counts,
        "access_m": 500,
        "lng": 105.78 + i / 1000,
        "lat": 21.02,
    }


def test_reconcile_points_and_abstain_if_all_weighted_factors_are_equal():
    rows = [site(0, 3000, 0), site(9, 6000, 3)]
    data = select(rows, Recommend(ward="00166"))
    for r in data["results"]:
        e = r["evidence"]
        assert sum(f["points"] for f in e["factors"]) == pytest.approx(r["score"])
        assert sum(f["normalized_weight"] for f in e["factors"]) == pytest.approx(1)
        assert e["status"] == ("exploratory" if r["flags"] else "screening")
    weights = dict.fromkeys(DEFAULTS, 0) | {"access": 100}
    fixed = select(rows, Recommend(ward="00166", weights=weights))
    assert fixed["status"] == "insufficient_comparison"
    assert all(r["evidence"]["status"] == "insufficient_comparison" for r in fixed["results"])


def test_no_shift_for_ties_or_unused_competition(monkeypatch):
    from app.services import recommendations as service

    zones = [site(1, cafes=2), site(10, cafes=3)]
    monkeypatch.setattr(service, "query_one", lambda *_: dict(extent=1000, name="A", has_supply=True))
    monkeypatch.setattr(service, "candidates", lambda *_: zones)
    monkeypatch.setattr(service, "metrics", lambda _: None)
    assert service.recommend(Recommend(ward="00166"))["sensitivity"] is None
    zones[0]["counts"]["transit"] = 2
    result = service.recommend(Recommend(ward="00166", weights={"competition": 0}))
    assert result["status"] == "ok" and result["sensitivity"] is None
    assert service.recommend(Recommend(ward="00166"))["sensitivity"]["same_top"]


def test_spacing_and_weight_sensitivity():
    rows = [site(0, 2000, 0), site(1, 4000, 1), site(9, 8000, 8)]
    body = Recommend(ward="00166")
    result = select(rows, body)
    assert [r["i"] for r in result["results"]] == [9, 1]
    weights = dict.fromkeys(DEFAULTS, 0) | {"competition": 100}
    low_supply = select(rows, Recommend(ward="00166", weights=weights))["results"]
    assert [r["i"] for r in low_supply] == [0, 9]
    assert low_supply[0]["score"] == 100 and low_supply[-1]["score"] == 0
    assert "no_observed_competitor" in low_supply[0]["flags"]


def test_missing_data_and_constant_indicators():
    row = site(1)
    data = select(
        [
            row,
            row | {"population_estimate": None},
            row | {"counts": None},
            row | {"counts": dict.fromkeys(CATEGORIES, 0)},
            row | {"area_coverage": 0.86},
        ],
        Recommend(ward="00166", category="office"),
    )
    assert data["candidate_count"] == 5 and data["eligible_count"] == 1
    assert data["status"] == "insufficient_comparison"
    winner = data["results"][0]
    assert winner["score"] == 50
    assert winner["indicators"]["anchors"] == 0
    assert winner["indicators"]["competition"] == 3


@pytest.mark.parametrize(
    "invalid",
    [
        {"weights": {"access": True}},
        {"weights": {"bad": 1}},
        {"weights": {"competition": float("nan")}},
        {"weights": dict.fromkeys(DEFAULTS, 0)},
        {"radius_m": 199},
        {"category": "invalid"},
        {"spacing_m": 0},
        {"limit": 16},
        {"ward": "123"},
    ],
)
def test_invalid_recommendation(invalid):
    with pytest.raises(ValidationError):
        Recommend.model_validate({"ward": "00166"} | invalid)
