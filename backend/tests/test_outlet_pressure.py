import copy
from typing import Any

import pytest

from app.services.outlet_pressure import pressure


def test_competition_ranks_preserve_order_and_fields() -> None:
    rows = [
        {"geo_code": "00001", "name": "A", "food": 4, "retail": 10, "business": 0},
        {"geo_code": "00002", "name": "B", "food": 10, "retail": 5, "business": 7},
        {"geo_code": "00003", "name": "C", "food": 10, "retail": 5, "business": 7},
        {"geo_code": "00004", "name": "D", "food": 0, "retail": 5, "business": 2},
        {"geo_code": "00005", "name": "E", "food": 4, "retail": 1, "business": 7},
    ]
    snapshot = copy.deepcopy(rows)
    out = pressure(rows)

    assert rows == snapshot
    assert out is not rows
    assert all(new_row is not old_row for new_row, old_row in zip(out, rows, strict=True))
    assert [r["geo_code"] for r in out] == ["00001", "00002", "00003", "00004", "00005"]
    assert [r["name"] for r in out] == ["A", "B", "C", "D", "E"]
    assert [r["food_rank"] for r in out] == [3, 1, 1, 0, 3]
    assert [r["retail_rank"] for r in out] == [1, 2, 2, 2, 5]
    assert [r["business_rank"] for r in out] == [0, 1, 1, 4, 1]


def test_empty_single_all_zero_and_missing_keys() -> None:
    assert pressure([]) == []

    single = pressure([{"food": 3, "retail": 0, "business": 9}])
    assert single == [
        {"food": 3, "retail": 0, "business": 9, "food_rank": 1, "retail_rank": 0, "business_rank": 1}
    ]

    zeros = pressure(
        [
            {"food": 0, "retail": 0, "business": 0},
            {"food": None},
        ]
    )
    assert zeros == [
        {"food": 0, "retail": 0, "business": 0, "food_rank": 0, "retail_rank": 0, "business_rank": 0},
        {"food": None, "food_rank": 0, "retail_rank": 0, "business_rank": 0},
    ]


def test_all_tied_positive() -> None:
    rows = [{"food": 5, "retail": 2, "business": 1} for _ in range(3)]
    out = pressure(rows)
    assert all((r["food_rank"], r["retail_rank"], r["business_rank"]) == (1, 1, 1) for r in out)


@pytest.mark.parametrize(
    "bad_row",
    [
        {"food": -1, "retail": 0, "business": 0},
        {"food": True, "retail": 0, "business": 0},
        {"food": 0, "retail": 1.5, "business": 0},
        {"food": 0, "retail": 0, "business": "3"},
    ],
)
def test_invalid_counts_raise(bad_row: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        pressure([bad_row])
