"""JSON API dưới tiền tố /api/v1. Frontend (trang HTMX và map.js qua proxy) gọi vào đây."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    account,
    coffee,
    companies,
    expansion,
    guides,
    isochrones,
    locations,
    market_gaps,
    meta,
    payment,
    pois,
    project,
    quality,
    recommendations,
    references,
    regions,
    research,
    roads,
    scoring,
    search,
    studio,
    survey,
    wemap,
)

api_router = APIRouter(prefix="/api/v1")
for r in (
    account.router,
    payment.router,
    project.router,
    coffee.router,
    locations.router,
    recommendations.router,
    isochrones.router,
    market_gaps.router,
    meta.router,
    companies.router,
    expansion.router,
    guides.router,
    references.router,
    wemap.router,
    research.router,
    quality.router,
    regions.router,
    pois.router,
    roads.router,
    search.router,
    studio.router,
    survey.router,
    scoring.router,
):
    api_router.include_router(r)
