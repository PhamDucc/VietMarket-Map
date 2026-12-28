from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.services.coffee_cache import cross_check, grid_snapshot, snapshot
from app.services.coffee_pdf import pdf
from app.services.plans import require
from app.services.start import start
from pipelines.chain_benchmark import benchmark as chain_check
from pipelines.coffee_anchors import matches
from pipelines.coffee_gap import gap
from pipelines.coffee_prices import benchmark
from pipelines.coffee_score import with_parts
from pipelines.coffee_segments import segments
from pipelines.coffee_sources import SOURCES
from pipelines.coffee_stability import compare
from pipelines.customer_balance import compare_supply, verdict
from pipelines.customer_choices import Segment, choices
from pipelines.customer_evidence import evidence
from pipelines.customer_personas import profiles
from pipelines.customer_reviews import reviews
from pipelines.customer_transactions import transactions
from pipelines.customer_validation import validate

router = APIRouter(prefix="/coffee", tags=["coffee"])


@router.get("")
def study():
    data = snapshot()
    return dict(
        wards=data["wards"],
        sources=SOURCES,
        summary=data["summary"],
        audit=data["audit"],
        stability=data["stability"],
        comparison=compare(data["stability"]),
        research=dict(
            transactions=transactions(),
            scenarios=choices(data["wards"]),
            chains=chain_check(data["wards"], data["points"]),
            evidence=evidence(),
            reviews=reviews(),
            validation=validate(data["wards"], data["points"]),
        ),
    )


@router.get("/grid")
def cells(max_cafes: int = Query(100, ge=0, le=1000), school_m: int = Query(0, ge=0, le=5000)):
    d = grid_snapshot()
    return dict(
        cells=matches(with_parts(d["cells"]), max_cafes, school_m),
        total=len(d["cells"]),
        holdout=d["holdout"],
    )


@router.get("/report.pdf", dependencies=[Depends(require("export"))])
def report(cell: str = Query("", max_length=40)):
    d = snapshot()
    if cell and not any(c["id"] == cell for c in d["cells"]):
        raise HTTPException(404, "Không có ô này.")
    return Response(pdf(d, cell), media_type="application/pdf")


@router.get("/start")
def first_step(
    group: Segment = "office",
    budget: int = Query(35000, ge=15000, le=100000),
    ward: str = Query("", max_length=32),
):
    """Bước Chọn trên trang bản đồ: nhóm khách, món trong ngân sách và phường nên xem trước."""
    return start(group, budget, ward)


@router.get("/{code}")
def detail(code: str):
    d = snapshot()
    row = next((r for r in d["wards"] if r["code"] == code), None)
    if not row:
        raise HTTPException(404, "Không có địa bàn.")
    balance = compare_supply(row, d["wards"])
    return dict(
        segments=segments(row),
        prices=benchmark(),
        gap=gap(row),
        points=d["points"].get(code, []),
        check=cross_check(code),
        personas=profiles(row),
        balance=balance,
        verdict=verdict(balance),
    )
