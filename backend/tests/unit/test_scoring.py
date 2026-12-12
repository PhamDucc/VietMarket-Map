import pytest

from app.services.scoring import (
    DEFAULT_WEIGHTS,
    clean_weights,
    normalize,
    rank_with_sensitivity,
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


def test_clean_weights_drops_unknown_and_negative():
    assert clean_weights({"size": -5, "foo": 10, "access": 12}) == {"size": 0.0, "access": 12.0}


def test_more_customers_and_less_competition_ranks_higher():
    good = area("good", population=50000, edu=10, cafe=1)
    bad = area("bad", population=10000, edu=1, cafe=20)
    res = score_all([bad, good])
    assert [r["geo_code"] for r in res] == ["good", "bad"]
    assert [r["rank"] for r in res] == [1, 2]
    assert res[0]["score"] > res[1]["score"]


def test_contributions_explain_score():
    res = score_all([area("a", population=100, edu=2, cafe=1), area("b", population=50, edu=1, cafe=3)])
    for r in res:
        assert r["score"] == pytest.approx(r["base"] + sum(r["contributions"].values()), abs=0.3)
        assert r["contributions"]["competition"] <= 0


def test_missing_data_is_reported_and_lowers_confidence():
    full = area("full", population=1000, edu=2, cafe=1, verified=3, demand=0.5)
    partial = area("partial", population=None, edu=2, cafe=1, verified=3, demand=None)
    res = {r["geo_code"]: r for r in score_all([full, partial])}
    assert set(res["partial"]["missing"]) == {"size", "demand"}
    assert res["partial"]["confidence"] < res["full"]["confidence"]
    assert any("Thiếu dữ liệu" in f for f in res["partial"]["flags"])
    assert res["partial"]["recommendation"] == "Khảo sát tiếp"


def test_demo_and_modeled_population_lower_confidence():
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
    assert res["obs"]["confidence"] > res["mod"]["confidence"] > res["demo"]["confidence"]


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


def test_default_weights_match_report_formula():
    # 30% quy mô + 25% tiếp cận + 25% nhu cầu - 20% cạnh tranh (báo cáo tuần 1 mục 4.3)
    assert DEFAULT_WEIGHTS == {"size": 30.0, "access": 25.0, "demand": 25.0, "competition": 20.0}
