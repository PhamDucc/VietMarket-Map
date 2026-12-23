from copy import deepcopy
from io import BytesIO

import pytest
from fastapi import HTTPException
from openpyxl import load_workbook
from pydantic import ValidationError

from app.services.company_review import review
from app.services.market_area import CATEGORIES
from app.services.registry import classify
from app.services.segments import SECTORS
from app.services.studio import Comparison, Study, estimate
from app.services.studio_reports import workbook

ROWS = [
    dict(
        ward="00004",
        name="A",
        population=10000,
        counts=dict(office=5, cafe=2),
        competitors={"cafe": ["a", "b"]},
        area_km2=2,
    ),
    dict(ward="00008", name="B", population=5000, counts={}, competitors=None, area_km2=1),
]


def test_baseline_and_observed_zero_are_distinct():
    assert set(SECTORS) == set(CATEGORIES)
    study = Study.model_validate({"transactions": [{"ward": "00004", "orders": 0}], "period": "2025-01"})
    a, b = estimate(study, deepcopy(ROWS))["wards"]
    assert a["per_10k"] == 2 and a["per_km2"] == 1
    assert a["demand"] == 100 and a["orders"] == 0 and a["with_orders"] is None
    assert b["orders"] is None and b["with_orders"] is None and b["demand"] is None
    assert estimate(Study(category="office"), deepcopy(ROWS))["prices"] is None


@pytest.mark.parametrize("n,score", [(0, None), (10, 70)])
def test_comparable_orders_only(n, score):
    rows = deepcopy(ROWS)
    rows[1]["counts"] = {"office": 2}
    study = Study.model_validate(
        {
            "transactions": [{"ward": "00004", "orders": 0}, {"ward": "00008", "orders": n}],
            "period": "2025-01",
        }
    )
    assert estimate(study, rows)["wards"][0]["with_orders"] == score


def test_no_estimates_when_source_missing():
    with pytest.raises(HTTPException) as exc:
        estimate(Study(), [])
    assert exc.value.status_code == 503
    with pytest.raises(HTTPException) as exc:
        estimate(
            Study.model_validate({"transactions": [{"ward": "11111", "orders": 1}], "period": "2025-01"}),
            deepcopy(ROWS),
        )
    assert exc.value.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"period": "2025-13"},
        {"transactions": [{"ward": "00004", "orders": 3}]},
        {"period": "2025-01", "transactions": [{"ward": "00004", "orders": 2}] * 2},
        {"period": "2025-01", "transactions": [{"ward": "00004", "orders": -2}]},
        {"request_wemap": True},
    ],
)
def test_reject_mixed_inputs(body):
    with pytest.raises(ValidationError):
        Study.model_validate(body)


def test_distinct_sites():
    with pytest.raises(ValidationError):
        Comparison.model_validate({"sites": [{"name": "A", "lng": 105.83, "lat": 21.07}] * 2})


def test_workbook_has_no_formulas():
    raw = workbook({"Hà Nội": [["Mặt bằng", "Số"], ["=1+2", 5]]})
    sheet = load_workbook(BytesIO(raw)).active
    assert sheet["A2"].data_type == "s" and sheet["B2"].value == 5


def test_public_details_preserve_identity_and_budget():
    row = dict(
        site_id="HN-1",
        name="Chi nhánh ABC",
        registration_code="",
        url="u",
        industry="",
        kind="",
        tier="R",
        address="Ngõ 12, Phường A",
    )
    data = [
        row,
        {**row, "site_id": "HN-2"},
        {**row, "site_id": "HN-3", "address": "B", "tier": "V"},
        {**row, "site_id": "HN-4", "address": "B"},
    ]
    source = {
        "ten": row["name"],
        "nguon": "u",
        "dia_chi": row["address"],
        "industry": "Phục vụ",
        "collected": "2025-01-01",
        "registration": "0123456789",
    }
    classify(data, {"HN-1": source, "HN-2": source, "HN-3": source})
    assert not data[2]["industry"] and not data[2]["registration_code"]
    done = review(data, "chi nhanh", 0, 10)
    assert not done["queue"]["proposed"] and done["queue"]["calls"] == 0
    assert done["possible_duplicates"] == 2 and done["roles"]["branch"] == 4
    batch = review(data, "", 3, 10)["queue"]
    assert len(batch["proposed"]) == 1 and batch["impact"] == 2 and not batch["calls"]
