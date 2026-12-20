from app.services.secondary import scenario


def test_sensitivity_keeps_the_same_population():
    rows = [
        {
            "geo_code": str(i),
            "area_km2": 1,
            "residents": 10 * i,
            "measures": {
                key: {"value": i}
                for key in (["access", "anchors", "competition"] if i else ["access", "anchors"])
            },
        }
        for i in range(4)
    ]
    all_rows = scenario(rows, "sample")
    assert all_rows["eligible_count"] == 3
    assert not all_rows["survey_used"]
    assert "business" not in all_rows["active"]
    assert all_rows["results"][-1]["rank"] is None
    assert all_rows["results"][-1]["missing"] == ["competition"]
    winner = all_rows["results"][0]
    assert winner["ranks_by_competition_weight"] == {"5": 1, "25": 1}
    assert scenario(rows, "sample", ["3"])["results"] == [winner]
