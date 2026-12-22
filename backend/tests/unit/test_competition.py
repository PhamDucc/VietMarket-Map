from app.services.competition import compare_supply


def test_only_observed_areas_with_population_are_ranked():
    r = dict(observed=2, residents=10000, area_km2=2, confidence="observed")
    missing = dict(r, observed=0, confidence="exploratory")
    partial = dict(r, residents=None, confidence="insufficient")
    wards = [r, dict(r, observed=4, residents=20000), dict(r, observed=8), missing, partial]
    result = compare_supply(r, wards)
    assert result["comparison"] == dict(rank_desc=2, other_tied_areas=1, including_selected=3)
    close = dict(r, residents=9999)
    assert compare_supply(r, [r, close])["comparison"] == dict(
        rank_desc=2, other_tied_areas=0, including_selected=2
    )
    assert result["per_km2"] == 1
    assert result["areas_without_cafe_observations"] == 1
    for other in [missing, partial]:
        data = compare_supply(other, wards)
        assert data["comparison"] is data["per_10k_residents"] is data["market_share"] is None
    assert compare_supply(r, [r])["comparison"] is None
