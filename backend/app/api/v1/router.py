"""JSON API dưới tiền tố /api/v1. Frontend (trang HTMX và map.js qua proxy) gọi vào đây."""

from fastapi import APIRouter

from app.api.v1.endpoints import meta, pois, regions, scoring, search, survey

api_router = APIRouter(prefix="/api/v1")
for r in (meta.router, regions.router, pois.router, search.router, survey.router, scoring.router):
    api_router.include_router(r)
