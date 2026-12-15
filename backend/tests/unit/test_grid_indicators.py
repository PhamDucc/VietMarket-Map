"""Percentile có hòa hạng, thiếu dữ liệu và chiều biến thiên công thức."""

import pytest

from pipelines.transform.grid_indicators import calculate, percentile


def cell(code="a", population=0, complete=True, road=0, transit=0, distance=0):
    return dict(
        cell_id=code,
        population_cell=population,
        pois_complete=complete,
        nearest_complete=complete,
        education_400m=0,
        office_400m=0,
        nearest_road_m=road,
        nearest_transit_m=transit,
        competitors=[dict(distance_m=distance)],
        competitors_400m=1,
        verified_competitors=0,
    )


def test_percentile_ties_singleton_empty():
    assert percentile({}) == {}
    assert percentile({"a": 12}) == {"a": 50}
    assert percentile(dict(a=0, b=0, c=9)) == dict(a=0, b=0, c=100)


def test_q_common_comparison_null_and_zero():
    rows = [cell("a", 0), cell("b", 100), cell("c", None), cell("d", 1000, False)]
    calculate(rows)
    assert rows[0]["values"]["q_raw"] == 0
    assert rows[1]["values"]["q_raw"] == 50
    assert rows[2]["values"]["q_raw"] is None
    assert all(v is None for v in rows[3]["values"].values())
    assert rows[1]["q_comparison_size"] == 2


def test_distance_monotonicity_and_singleton():
    near, far = cell(), cell("b", road=400, transit=400, distance=400)
    calculate([near, far])
    assert near["values"]["a_raw"] == near["values"]["c_raw"] == 1
    assert far["values"]["a_raw"] == far["values"]["c_raw"] == 0.5
    single = cell()
    calculate([single])
    assert single["values"]["q_raw"] == 50
    assert single["quality"]["q_raw"] == "singleton_comparison"


@pytest.mark.parametrize("field", ["nearest_road_m", "nearest_transit_m"])
def test_missing_distance_is_not_zero(field):
    row = cell()
    row[field] = None
    calculate([row])
    assert row["values"]["a_raw"] is None
