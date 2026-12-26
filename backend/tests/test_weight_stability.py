import copy
from typing import Any

import pytest

from app.services.weight_stability import weight_stability


def _area(
    code: str,
    name: str,
    pop: float | None,
    *,
    area_km2: float | None = 1.0,
    edu: float | None = 0,
    office: float | None = 0,
    transit: float | None = 0,
    cafe: float | None = 0,
    demand: float | None = None,
) -> dict[str, Any]:
    return {
        "geo_code": code,
        "name": name,
        "population": pop,
        "area_km2": area_km2,
        "n_education": edu,
        "n_office": office,
        "n_transit": transit,
        "n_cafe": cafe,
        "demand_index": demand,
    }


def _sample(demands: tuple[float | None, ...] = (None,) * 6) -> list[dict[str, Any]]:
    specs = [
        ("00001", "A", 100, 10, 0),
        ("00002", "B", 90, 9, 1),
        ("00003", "C", 80, 8, 2),
        ("00004", "D", 70, 7, 3),
        ("00005", "E", 100, 0, 10),
        ("00006", "F", 0, 10, 10),
    ]
    return [
        _area(code, name, pop, edu=edu, cafe=cafe, demand=demand)
        for (code, name, pop, edu, cafe), demand in zip(specs, demands, strict=True)
    ]


def test_stability_drops_demand_and_detects_flips() -> None:
    out = weight_stability(_sample())
    assert out["eligible"] == 6
    assert out["top_k"] == 5
    assert out["stable_count"] == 4
    assert len(out["scenarios"]) == 7
    assert "demand" not in {s["indicator"] for s in out["scenarios"]}
    assert all("demand" not in s["weights"] for s in out["scenarios"])

    by_code = {r["geo_code"]: r for r in out["rows"]}
    for idx, code in enumerate(("00001", "00002", "00003", "00004"), 1):
        assert by_code[code] == {
            "geo_code": code,
            "name": by_code[code]["name"],
            "rank": idx,
            "best": idx,
            "worst": idx,
            "top_hits": 7,
        }
    assert by_code["00005"] == {
        "geo_code": "00005",
        "name": "E",
        "rank": 5,
        "best": 5,
        "worst": 6,
        "top_hits": 6,
    }
    assert by_code["00006"] == {
        "geo_code": "00006",
        "name": "F",
        "rank": 6,
        "best": 5,
        "worst": 6,
        "top_hits": 1,
    }


def test_stability_includes_demand_when_present() -> None:
    out = weight_stability(_sample((100, 90, 80, 70, 50, 50)))
    assert out["eligible"] == 6
    assert out["top_k"] == 5
    assert out["stable_count"] == 4
    assert len(out["scenarios"]) == 9
    assert "demand" in {s["indicator"] for s in out["scenarios"]}

    by_code = {r["geo_code"]: r for r in out["rows"]}
    assert (by_code["00005"]["best"], by_code["00005"]["worst"], by_code["00005"]["top_hits"]) == (5, 6, 8)
    assert (by_code["00006"]["best"], by_code["00006"]["worst"], by_code["00006"]["top_hits"]) == (5, 6, 1)


def test_empty_ineligible_and_partial_missing() -> None:
    empty = {"eligible": 0, "scenarios": [], "top_k": 0, "stable_count": 0, "rows": []}
    assert weight_stability([]) == empty
    assert weight_stability(_sample(), {"size": 0, "access": 0, "competition": 0, "demand": 100}) == empty

    mixed = _sample()[:3] + [
        _area("00004", "D", 70, cafe=None),
        _area("00005", "E", None, edu=5, cafe=1),
    ]
    out = weight_stability(mixed)
    assert (out["eligible"], out["top_k"], out["stable_count"]) == (3, 3, 3)
    assert [r["geo_code"] for r in out["rows"]] == ["00001", "00002", "00003"]


def test_all_tied_and_zero_weight_excluded_without_mutating_inputs() -> None:
    tied = [_area(f"0000{i}", f"W{i}", 50, edu=5, cafe=2) for i in range(1, 7)]
    tied_out = weight_stability(tied)
    assert (tied_out["eligible"], tied_out["top_k"], tied_out["stable_count"]) == (6, 5, 5)
    assert all(r["best"] == r["worst"] == r["rank"] for r in tied_out["rows"])

    areas = _sample()
    weights = {"size": 60.0, "access": 0.0, "demand": 0.0, "competition": 40.0}
    areas_copy = copy.deepcopy(areas)
    weights_copy = copy.deepcopy(weights)
    out = weight_stability(tuple(areas), weights)
    assert areas == areas_copy
    assert weights == weights_copy
    assert len(out["scenarios"]) == 5
    assert {s["indicator"] for s in out["scenarios"]} == {None, "size", "competition"}


@pytest.mark.parametrize(
    "bad_weights",
    [
        {"size": -1},
        {"size": 0, "access": 0, "demand": 0, "competition": 0},
        {"size": float("nan")},
        {"size": float("inf")},
        {"size": True},
        {"size": 1e308, "access": 1e308},
    ],
)
def test_invalid_weights_raise(bad_weights: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        weight_stability(_sample(), bad_weights)


def test_duplicate_geo_code_raises() -> None:
    with pytest.raises(ValueError):
        weight_stability([_area("00001", "A", 10), _area("00001", "B", 20)])


def test_large_finite_weight_keeps_scenarios_finite() -> None:
    assert weight_stability(_sample(), {"size": 1.6e308})["eligible"] > 0
