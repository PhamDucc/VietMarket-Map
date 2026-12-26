import copy
from typing import Any

import pytest

from app.services.scoring import score_all as real_score_all
from pipelines.chain_benchmark import benchmark


def _ward(
    code: str,
    *,
    name: str | None = None,
    area: float | None = 1.0,
    population: int | None = 10000,
    education: int | None = 1,
    office: int | None = 1,
    transit: int | None = 1,
    count: int = 1,
) -> dict[str, Any]:
    return {
        "code": code,
        "name": name if name is not None else f"Phường {code}",
        "area": area,
        "population": population,
        "education": education,
        "office": office,
        "transit": transit,
        "count": count,
    }


def _cafes(*names: str | None) -> list[dict[str, Any]]:
    return [{"name": name} for name in names]


def _two_brand_fixture() -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    points = {
        "00001": _cafes("Độc lập 1", "Độc lập 2", "Cộng Cà Phê - A"),
        "00002": _cafes("Độc lập 1", "Độc lập 2", "Độc lập 3", "Độc lập 4", "Độc lập 5"),
        "00003": _cafes("Độc lập 1", "Độc lập 2", "Độc lập 3"),
        "00004": _cafes("Độc lập 1", *["Highlands Coffee - B"] * 8, "Cộng Càphê"),
        "00005": _cafes("Độc lập 1", "Highlands Coffee"),
    }
    wards = [
        _ward("00001", population=50000, education=1, office=1, transit=1, count=len(points["00001"])),
        _ward("00002", population=40000, education=2, office=2, transit=2, count=len(points["00002"])),
        _ward("00003", population=30000, education=3, office=3, transit=3, count=len(points["00003"])),
        _ward("00004", population=35000, education=4, office=4, transit=4, count=len(points["00004"])),
        _ward("00005", population=10000, education=5, office=5, transit=5, count=len(points["00005"])),
    ]
    return wards, points


def test_separate_chains_and_no_leakage(monkeypatch: pytest.MonkeyPatch) -> None:
    wards, points = _two_brand_fixture()
    wards_before = copy.deepcopy(wards)
    points_before = copy.deepcopy(points)
    seen_cafes: list[dict[str, int]] = []

    def spy_score_all(areas: list[dict[str, Any]]) -> list[dict[str, Any]]:
        assert all(area["demand_index"] is None for area in areas)
        seen_cafes.append({area["geo_code"]: area["n_cafe"] for area in areas})
        return real_score_all(areas)

    monkeypatch.setattr("pipelines.chain_benchmark.score_all", spy_score_all)

    result = benchmark(wards, points)

    assert wards == wards_before
    assert points == points_before
    # Only the two present brands are evaluated; empty brands are skipped.
    assert seen_cafes == [
        {"00001": 3, "00002": 5, "00003": 3, "00004": 2, "00005": 1},
        {"00001": 2, "00002": 5, "00003": 3, "00004": 9, "00005": 2},
    ]
    assert result == {
        "rows": [
            {
                "brand": "Highlands Coffee",
                "sample": 9,
                "top": 1,
                "eligible": 5,
                "density": 0,
                "supply": 0,
                "model": 8,
            },
            {
                "brand": "Cộng Cà Phê",
                "sample": 2,
                "top": 1,
                "eligible": 5,
                "density": 1,
                "supply": 1,
                "model": 1,
            },
        ]
    }


def test_no_leakage_invariance_when_adding_target_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    wards_a, points_a = _two_brand_fixture()
    wards_b = copy.deepcopy(wards_a)
    points_b = copy.deepcopy(points_a)
    points_b["00004"].extend(_cafes(*["Highlands Coffee - Extra"] * 20))
    wards_b[3]["count"] = len(points_b["00004"])

    captured: list[list[dict[str, Any]]] = []

    def spy_score_all(areas: list[dict[str, Any]]) -> list[dict[str, Any]]:
        captured.append(copy.deepcopy(areas))
        return real_score_all(areas)

    monkeypatch.setattr("pipelines.chain_benchmark.score_all", spy_score_all)

    row_a = next(r for r in benchmark(wards_a, points_a)["rows"] if r["brand"] == "Highlands Coffee")
    highlands_areas_a = captured[0]
    captured.clear()

    row_b = next(r for r in benchmark(wards_b, points_b)["rows"] if r["brand"] == "Highlands Coffee")
    highlands_areas_b = captured[0]

    assert highlands_areas_a == highlands_areas_b
    assert row_b["eligible"] == row_a["eligible"] == 5
    assert row_b["top"] == row_a["top"] == 1
    assert row_b["sample"] == row_a["sample"] + 20
    assert row_b["density"] == row_a["density"] == 0
    assert row_b["supply"] == row_a["supply"] == 0
    assert row_b["model"] == row_a["model"] + 20


def test_consistent_tie_breaking_same_eligible_set_and_top_size() -> None:
    # Wards 00001..00003 tie identically on density, supply, and score_all,
    # while names intentionally sort opposite to geo_code.
    # Ward 00006 has missing education -> excluded from all three comparators.
    points = {
        "00001": _cafes("Độc lập 1", "Độc lập 2", "Độc lập 3", "Độc lập 4", *["Phúc Long"] * 3),
        "00002": _cafes("Độc lập 1", "Độc lập 2", "Độc lập 3", "Độc lập 4", "Phúc Long"),
        "00003": _cafes("Độc lập 1", "Độc lập 2", "Độc lập 3", "Độc lập 4", *["Phúc Long"] * 5),
        "00004": _cafes("Độc lập 1"),
        "00005": _cafes("Độc lập 1"),
        "00006": _cafes(*["Độc lập"] * 50, *["Phúc Long"] * 10),
    }
    wards = [
        _ward("00001", name="Phường Z", population=30000, education=5, office=5, transit=5, count=7),
        _ward("00002", name="Phường A", population=30000, education=5, office=5, transit=5, count=5),
        _ward("00003", name="Phường M", population=30000, education=5, office=5, transit=5, count=9),
        _ward("00004", name="Phường D", population=10000, education=1, office=1, transit=1, count=1),
        _ward("00005", name="Phường E", population=10000, education=1, office=1, transit=1, count=1),
        _ward(
            "00006", name="Phường Missing", population=999999, education=None, office=50, transit=50, count=60
        ),
    ]

    forward = benchmark(wards, points)
    reversed_order = benchmark(reversed(wards), points)

    expected = {
        "rows": [
            {
                "brand": "Phúc Long",
                "sample": 9,
                "top": 1,
                "eligible": 5,
                "density": 3,
                "supply": 3,
                "model": 3,
            }
        ]
    }
    assert forward == expected
    assert reversed_order == expected


def test_all_four_brands_and_name_boundaries() -> None:
    points = {
        "00001": _cafes("Độc lập", "HIGHLANDS COFFEE - Tràng Tiền", "Highlands Coffeehouse"),
        "00002": _cafes("Độc lập", "  the   coffee   house  Cầu Giấy", "The Coffee Houses"),
        "00003": _cafes("Độc lập", "Phuc Long Coffee & Tea", "Trà sữa Phúc Long"),
        "00004": _cafes("Độc lập", "Cộng Cà Phê", "CONG CAPHE 24h", "Quán Cộng Cà Phê"),
        "00005": _cafes("Độc lập", None, ""),
        "00006": _cafes("Độc lập"),
    }
    wards = [
        _ward(
            f"0000{i}", population=10000 * i, education=i, office=i, transit=i, count=len(points[f"0000{i}"])
        )
        for i in range(1, 7)
    ]

    result = benchmark(wards, points)
    by_brand = {row["brand"]: row for row in result["rows"]}

    assert list(by_brand) == ["Highlands Coffee", "The Coffee House", "Phúc Long", "Cộng Cà Phê"]
    assert by_brand["Highlands Coffee"]["sample"] == 1
    assert by_brand["The Coffee House"]["sample"] == 1
    assert by_brand["Phúc Long"]["sample"] == 1
    assert by_brand["Cộng Cà Phê"]["sample"] == 2
    assert all(row["eligible"] == 6 and row["top"] == 2 for row in result["rows"])


def test_brand_specific_eligible_set_when_ward_has_only_target_chain() -> None:
    points = {
        "00001": _cafes("Độc lập", "Highlands Coffee", "Phúc Long"),
        "00002": _cafes("Độc lập", "Highlands Coffee", "Phúc Long"),
        "00003": _cafes("Độc lập", "Highlands Coffee", "Phúc Long"),
        "00004": _cafes("Độc lập", "Highlands Coffee", "Phúc Long"),
        "00005": _cafes("Độc lập", "Highlands Coffee", "Phúc Long"),
        "00006": _cafes("Highlands Coffee", "Highlands Coffee"),
    }
    wards = [
        _ward(
            f"0000{i}", population=10000 * i, education=i, office=i, transit=i, count=len(points[f"0000{i}"])
        )
        for i in range(1, 7)
    ]

    by_brand = {row["brand"]: row for row in benchmark(wards, points)["rows"]}

    assert by_brand["Highlands Coffee"]["eligible"] == 5
    assert by_brand["Highlands Coffee"]["top"] == 1
    assert by_brand["Highlands Coffee"]["sample"] == 5
    assert by_brand["Phúc Long"]["eligible"] == 6
    assert by_brand["Phúc Long"]["top"] == 2
    assert by_brand["Phúc Long"]["sample"] == 5


def test_missing_empty_and_invalid_inputs() -> None:
    wards, points = _two_brand_fixture()

    assert benchmark([], {}) == {"rows": []}
    assert benchmark(None, points) == {"rows": []}
    assert benchmark(wards, None) == {"rows": []}
    assert benchmark(wards[:4], points) == {"rows": []}

    # Count mismatch aborts cleanly without leaking stale counts.
    mismatch_points = copy.deepcopy(points)
    mismatch_points["00001"].clear()
    assert benchmark(wards, mismatch_points) == {"rows": []}

    # Duplicate ward codes rejected.
    assert benchmark([*wards, copy.deepcopy(wards[0])], points) == {"rows": []}

    # Dropping one ward due to missing population/area/education leaves < 5 eligible -> empty.
    missing_pop = copy.deepcopy(wards)
    missing_pop[0]["population"] = None
    assert benchmark(missing_pop, points) == {"rows": []}

    zero_area = copy.deepcopy(wards)
    zero_area[0]["area"] = 0
    assert benchmark(zero_area, points) == {"rows": []}

    missing_edu = copy.deepcopy(wards)
    missing_edu[0]["education"] = None
    assert benchmark(missing_edu, points) == {"rows": []}

    # Brand present only in an ineligible ward has empty eligible sample -> omitted.
    only_ineligible_points = {f"0000{i}": _cafes("Độc lập") for i in range(1, 6)}
    only_ineligible_points["00006"] = _cafes("Độc lập", "The Coffee House")
    only_ineligible_wards = [
        _ward(f"0000{i}", population=10000 * i, education=i, office=i, transit=i, count=1)
        for i in range(1, 6)
    ] + [_ward("00006", population=60000, education=None, office=6, transit=6, count=2)]
    assert benchmark(only_ineligible_wards, only_ineligible_points) == {"rows": []}
