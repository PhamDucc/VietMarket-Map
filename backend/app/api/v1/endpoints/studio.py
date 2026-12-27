"""Local market research workspace. No vendor API, user uploads or server storage."""

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.services.company_review import directory
from app.services.plans import require
from app.services.research_points import overlay_data
from app.services.studio import Comparison, Study, compare, dashboard
from app.services.studio_reports import Report, pdf, tables, workbook
from app.services.supply import Source

router = APIRouter(prefix="/studio", tags=["studio"])


@router.get("/points")
def map_points(
    layer: Literal["cafe", "alleys"],
    supply: Source = "merged",
    ward: str = Query("", pattern="^([0-9]{5})?$"),
) -> dict[str, Any]:
    return overlay_data(layer, supply, ward)


@router.post("/dashboard")
def indicators(payload: Study) -> dict[str, Any]:
    return dashboard(payload)


@router.post("/sites", dependencies=[Depends(require("site_compare"))])
def locations(payload: Comparison) -> dict[str, Any]:
    return {"sites": compare(payload), "radius": payload.radius, "category": payload.category}


@router.get("/verification")
def verification(
    q: str = Query("", max_length=100),
    budget: int = Query(0, ge=0, le=30),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    basis: Literal[
        "directory",
        "public_detail",
        "registration",
        "name_keyword",
        "conflict",
        "keyword_conflict",
        "unknown",
    ]
    | None = None,
    industry: str = Query("", max_length=500),
    accuracy: Literal["verified", "strong", "estimate", "check", "guide", "missing"] | None = None,
) -> dict[str, Any]:
    return directory(q, budget, limit, offset, basis, accuracy, industry)


@router.post("/report", dependencies=[Depends(require("export"))])
def download(payload: Report) -> Response:
    tabs = tables(payload)
    fmt = payload.format
    mime = (
        "application/pdf"
        if fmt == "pdf"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        pdf(tabs) if fmt == "pdf" else workbook(tabs),
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="vietmarket-hanoi.{fmt}"',
            "Cache-Control": "no-store",
        },
    )
