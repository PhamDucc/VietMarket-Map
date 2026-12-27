import pytest
from pydantic import ValidationError

from app.schemas.scoring import RankIn, RankRow
from app.services.scoring import (
    DEFAULT_WEIGHTS,
    NO_DEMAND_SCENARIO_FLAG,
    clean_weights,
    normalize,
    rank_with_sensitivity,
    resolve_weights,
    scenario_shares,
    score_all,
)


def area(
    code,
    *,
    population=None,
    area_km2=1.0,
    cafe=0,
    edu=0,
    office=0,
    transit=0,
    verified=0,
    demand=None,
    pop_status="observed",
):
    n_poi = cafe + edu + office + transit
    return {
        "geo_code": code,
        "name": code,
        "area_km2": area_km2,
        "population": population,
        "demand_index": demand,
        "n_cafe": cafe,
        "n_education": edu,
        "n_office": office,
        "n_transit": transit,
        "n_poi": n_poi,
        "n_verified": verified,
        "pop_status": pop_status if population is not None else None,
    }


def test_normalize_min_max_and_missing():
    assert normalize({"a": 0, "b": 5, "c": 10, "d": None}) == {"a": 0.0, "b": 0.5, "c": 1.0, "d": None}


def test_normalize_all_equal_gives_middle():
    assert normalize({"a": 3, "b": 3}) == {"a": 0.5, "b": 0.5}


def test_normalize_all_missing():
    assert normalize({"a": None}) == {"a": None}


def test_normalize_non_finite_treated_as_missing():
    assert normalize({"a": 0.0, "b": float("nan"), "c": float("inf"), "d": 10.0}) == {
        "a": 0.0,
        "b": None,
        "c": None,
        "d": 1.0,
    }


def test_clean_weights_drops_unknown_and_keeps_valid():
    assert clean_weights({"foo": 10, "access": 12, "competition": 0}) == {
        "access": 12.0,
        "competition": 0.0,
    }


@pytest.mark.parametrize(
    "bad_weights",
    [
        {"size": -5},
        {"competition": -0.1},
        {"unknown": -1},
        {"size": float("nan")},
        {"access": float("inf")},
        {"demand": float("-inf")},
        {"unknown": float("nan")},
        {"size": True},
    ],
)
def test_clean_weights_rejects_negative_and_non_finite(bad_weights):
    with pytest.raises(ValueError):
        clean_weights(bad_weights)


@pytest.mark.parametrize(
    "bad_weights",
    [
        {"size": 0, "access": 0, "demand": 0, "competition": 0},
        {"size": 0, "access": 0, "demand": 0, "competition": 0, "foo": 10},
        {"size": -5},
        {"competition": -0.1},
        {"unknown": -1},
        {"size": float("nan")},
        {"access": float("inf")},
        {"demand": float("-inf")},
        {"size": 1e308, "access": 1e308},
    ],
)
def test_rejects_invalid_weights_in_service_and_request_schema(bad_weights):
    with pytest.raises(ValueError):
        resolve_weights(bad_weights)
    with pytest.raises(ValueError):
        score_all([], bad_weights)
    with pytest.raises(ValidationError):
        RankIn(weights=bad_weights)


def test_rank_in_accepts_empty_and_valid_partial_overrides():
    assert RankIn().weights == {}
    assert RankIn(weights={"competition": 0}).weights == {"competition": 0.0}


def test_more_customers_and_less_competition_ranks_higher():
    good = area("good", population=50000, edu=10, cafe=1, demand=0.9)
    bad = area("bad", population=10000, edu=1, cafe=20, demand=0.1)
    res = score_all([bad, good])
    assert [r["geo_code"] for r in res] == ["good", "bad"]
    assert [r["rank"] for r in res] == [1, 2]
    assert res[0]["score"] == 100.0
    assert res[1]["score"] == 0.0
    assert res[0]["base"] == 0.0
    assert res[0]["contributions"]["competition"] == 20.0
    assert res[1]["contributions"]["competition"] == 0.0


def test_contributions_explain_score_exactly_and_invert_competition():
    rows = [
        area("a", population=100, edu=2, cafe=1, demand=0.8),
        area("b", population=50, edu=1, cafe=3, demand=0.4),
        area("c", population=20, edu=0, cafe=5, demand=0.1),
    ]
    res = {r["geo_code"]: r for r in score_all(rows)}
    for r in res.values():
        assert r["eligible"] is True
        assert 0.0 <= r["score"] <= 100.0
        assert r["base"] == 0.0
        assert r["contributions"]["competition"] >= 0.0
        assert r["score"] == pytest.approx(r["base"] + sum(r["contributions"].values()), abs=1e-9)
    assert res["a"]["contributions"]["competition"] > res["b"]["contributions"]["competition"]
    assert res["b"]["contributions"]["competition"] > res["c"]["contributions"]["competition"]


def test_largest_remainder_rounding_keeps_exact_score_sum():
    rows = [
        area(f"k{i}", population=1000 + i * 137, edu=i, office=i % 3, cafe=7 - i, demand=0.1 * i)
        for i in range(1, 8)
    ]
    res = score_all(rows, {"size": 1, "access": 1, "demand": 1, "competition": 1})
    for r in res:
        assert 0.0 <= r["score"] <= 100.0
        assert r["base"] == 0.0
        assert round(sum(r["contributions"].values()), 1) == r["score"]
        assert r["score"] == pytest.approx(sum(r["contributions"].values()), abs=1e-9)


def test_missing_data_marks_ineligible_without_redistribution():
    a1 = area("a1", population=50000, edu=10, cafe=1, verified=11, demand=0.8)
    a2 = area("a2", population=10000, edu=2, cafe=5, verified=7, demand=0.2)
    miss_size = area("miss_size", population=None, edu=5, cafe=1, verified=6, demand=0.9)
    miss_demand = area("miss_demand", population=40000, edu=8, cafe=2, verified=10, demand=None)
    zero_area = area("zero_area", population=40000, area_km2=0, edu=8, cafe=9999, verified=10, demand=0.9)

    baseline = {r["geo_code"]: r for r in score_all([a1, a2])}
    combined = score_all([a1, a2, miss_size, miss_demand, zero_area])
    by_code = {r["geo_code"]: r for r in combined}

    assert [r["geo_code"] for r in combined[:2]] == ["a1", "a2"]
    assert [r["rank"] for r in combined[:2]] == [1, 2]
    for code in ("a1", "a2"):
        assert by_code[code]["score"] == baseline[code]["score"]
        assert by_code[code]["contributions"] == baseline[code]["contributions"]

    for code, expected_missing in (
        ("miss_size", {"size"}),
        ("miss_demand", {"demand"}),
        ("zero_area", {"access", "competition"}),
    ):
        row = by_code[code]
        assert row["eligible"] is False
        assert row["rank"] == 0
        assert row["score"] == 0.0
        assert row["contributions"] == {}
        assert row["base"] == 0.0
        assert set(row["missing"]) == expected_missing
        assert row["status"] == "unknown" and row["reason"].startswith("Lý do: chưa có")
        assert "Không đủ dữ liệu để xếp hạng cùng tập" in row["flags"]
        assert any("Thiếu dữ liệu" in f for f in row["flags"])


def test_all_unsurveyed_uses_common_no_demand_scenario():
    x1 = area("x1", population=50000, edu=10, cafe=0, verified=10, demand=None)
    x2 = area("x2", population=10000, edu=1, cafe=10, verified=11, demand=None)
    x_miss = area("x_miss", population=None, edu=5, cafe=2, verified=7, demand=None)

    res = score_all([x1, x2, x_miss])
    by_code = {r["geo_code"]: r for r in res}
    surveyed_x1 = score_all(
        [
            area("x1", population=50000, edu=10, cafe=0, verified=10, demand=1.0),
            area("x2", population=10000, edu=1, cafe=10, verified=11, demand=0.0),
        ]
    )[0]

    assert all(NO_DEMAND_SCENARIO_FLAG in r["flags"] for r in res)
    assert by_code["x1"]["eligible"] is True
    assert by_code["x1"]["rank"] == 1
    assert by_code["x1"]["score"] == 100.0
    assert by_code["x1"]["base"] == 0.0
    assert "demand" not in by_code["x1"]["contributions"]
    assert by_code["x1"]["missing"] == ["demand"]
    assert by_code["x1"]["confidence"] < surveyed_x1["confidence"]
    assert "chưa chắc" in by_code["x1"]["recommendation"]

    assert by_code["x2"]["eligible"] is True
    assert by_code["x2"]["rank"] == 2
    assert by_code["x2"]["score"] == 0.0

    assert by_code["x_miss"]["eligible"] is False
    assert by_code["x_miss"]["rank"] == 0
    assert by_code["x_miss"]["score"] == 0.0
    assert by_code["x_miss"]["contributions"] == {}
    assert set(by_code["x_miss"]["missing"]) == {"size", "demand"}


def test_demand_only_weights_all_unsurveyed_leaves_all_ineligible():
    rows = [
        area("a", population=50000, edu=10, cafe=1, demand=None),
        area("b", population=10000, edu=1, cafe=5, demand=None),
    ]
    res = score_all(rows, {"size": 0, "access": 0, "demand": 100, "competition": 0})
    for r in res:
        assert r["eligible"] is False
        assert r["rank"] == 0
        assert r["score"] == 0.0
        assert r["contributions"] == {}
        assert r["missing"] == ["demand"]
        assert NO_DEMAND_SCENARIO_FLAG not in r["flags"]


def test_mixed_survey_does_not_use_no_demand_fallback():
    rows = [
        area("surveyed", population=30000, edu=5, cafe=2, demand=0.5),
        area("unsurveyed", population=50000, edu=10, cafe=0, demand=None),
    ]
    res = {r["geo_code"]: r for r in score_all(rows)}
    assert all(NO_DEMAND_SCENARIO_FLAG not in r["flags"] for r in res.values())
    assert res["surveyed"]["eligible"] is True
    assert res["surveyed"]["rank"] == 1
    assert res["unsurveyed"]["eligible"] is False
    assert res["unsurveyed"]["rank"] == 0
    assert res["unsurveyed"]["missing"] == ["demand"]


def test_demo_and_modeled_population_lower_confidence_without_changing_score():
    base = dict(population=1000, edu=1, cafe=1, verified=2, demand=1.0)
    res = {
        r["geo_code"]: r
        for r in score_all(
            [
                area("obs", **base),
                area("mod", pop_status="modeled", **base),
                area("demo", pop_status="demo", **base),
            ]
        )
    }
    assert res["obs"]["score"] == res["mod"]["score"] == res["demo"]["score"] == 50.0
    assert res["obs"]["confidence"] > res["mod"]["confidence"] > res["demo"]["confidence"]


def test_unobserved_cafes_are_missing_for_hanoi(monkeypatch):
    from app.services import ranking

    rows = [
        {
            **area(str(i), population=100 * i, cafe=c, edu=i, office=i, transit=i),
            "geography_version": "VN-2025",
        }
        for i, c in [(1, 0), (2, 8), (3, 1)]
    ]
    monkeypatch.setattr(ranking.regions_repo, "overview", lambda: rows)
    by_code = {x["geo_code"]: x for x in ranking.rank(None)["results"]}
    assert not by_code["1"]["eligible"]
    assert "competition" in by_code["1"]["missing"]
    assert "không có nghĩa là không có đối thủ" in by_code["1"]["reason"]
    assert by_code["2"]["recommendation"] == "Điểm dưới ngưỡng 60"
    assert by_code["3"]["recommendation"] == "Nên khảo sát tiếp, số liệu chưa chắc"
    assert rows[0]["n_cafe"] == 0


def test_recommendations_respect_score_and_confidence():
    high = area("high", population=50000, edu=10, cafe=0, verified=10, demand=1.0)
    low = area("low", population=10000, edu=1, cafe=20, verified=21, demand=0.0)
    res = {r["geo_code"]: r for r in score_all([high, low])}
    assert res["high"]["score"] == 100.0
    assert res["high"]["confidence"] == 1.0
    assert res["high"]["recommendation"] == "Nên khảo sát trước"
    assert res["low"]["score"] == 0.0
    assert res["low"]["confidence"] == 1.0
    assert res["low"]["recommendation"] == "Điểm dưới ngưỡng 60"
    assert res["low"]["status"] == "below" and res["high"]["status"] == "ahead"

    high_low_conf = area("hlc", population=50000, edu=10, cafe=0, verified=0, demand=1.0, pop_status="demo")
    res_hlc = {r["geo_code"]: r for r in score_all([high_low_conf, low])}
    assert res_hlc["hlc"]["score"] == 100.0
    assert res_hlc["hlc"]["confidence"] < 0.6
    assert res_hlc["hlc"]["recommendation"] == "Nên khảo sát tiếp, số liệu chưa chắc"


# a đông khách hơn b một chút nhưng nhiều đối thủ; c là khu nhỏ để chuẩn hóa không đẩy a, b về hai cực
A = area("a", population=31000, cafe=30)
B = area("b", population=30000, cafe=0)
C = area("c", population=10000, cafe=15)


def test_zero_competition_weight_changes_ranking():
    default = [r["geo_code"] for r in score_all([A, B, C])]
    no_comp = [r["geo_code"] for r in score_all([A, B, C], {"competition": 0})]
    assert default[:2] == ["b", "a"]
    assert no_comp[:2] == ["a", "b"]


def test_rank_change_against_default_weights():
    res = {r["geo_code"]: r for r in rank_with_sensitivity([A, B, C], {"competition": 0})}
    assert res["a"]["rank_default"] == 2 and res["a"]["rank"] == 1 and res["a"]["rank_change"] == 1
    assert res["b"]["rank_change"] == -1
    assert res["c"]["rank_change"] == 0


def test_rank_change_when_eligibility_changes():
    surveyed = area("s", population=10000, edu=1, cafe=5, demand=0.2)
    unsurveyed = area("u", population=50000, edu=10, cafe=0, demand=None)
    rows = rank_with_sensitivity([surveyed, unsurveyed], {"demand": 0})
    for r in rows:
        validated = RankRow.model_validate(r)
        assert validated.eligible is True
    by_code = {r["geo_code"]: r for r in rows}
    assert by_code["u"]["rank_default"] == 0
    assert by_code["u"]["rank"] == 1
    assert by_code["u"]["rank_change"] == 0
    assert by_code["s"]["rank_default"] == 1
    assert by_code["s"]["rank"] == 2
    assert by_code["s"]["rank_change"] == -1


def test_default_weights_match_report_formula():
    # 30% quy mô + 25% tiếp cận + 25% nhu cầu - 20% cạnh tranh (báo cáo tuần 1 mục 4.3)
    assert DEFAULT_WEIGHTS == {"size": 30.0, "access": 25.0, "demand": 25.0, "competition": 20.0}


def test_reason_names_the_deciding_factor():
    rows = [
        area("crowded", population=50000, edu=9, cafe=40, demand=None),
        area("quiet", population=9000, edu=1, cafe=2, demand=None),
        area("best", population=48000, edu=10, cafe=1, demand=None),
    ]
    res = {r["geo_code"]: r for r in score_all(rows, {"size": 20, "access": 20, "competition": 60})}
    assert res["crowded"]["reason"] == "Mất điểm nhiều nhất: đã có nhiều quán cà phê trên km²."
    assert res["best"]["reason"] == "Mạnh nhất: ít quán cà phê trên km²."
    assert "Mất điểm" in {r["geo_code"]: r for r in score_all(rows)}["quiet"]["reason"]


def test_shares_leave_out_demand_only_when_nobody_has_it():
    none = [area("a", demand=None), area("b", demand=None)]
    assert scenario_shares(none) == pytest.approx({"size": 40, "access": 100 / 3, "competition": 80 / 3})
    assert scenario_shares([*none, area("c", demand=0.4)]) == DEFAULT_WEIGHTS
    assert scenario_shares(none, {"size": 0, "access": 0, "competition": 0})["demand"] == 100
