"""Tạo ứng dụng FastAPI của backend: chỉ có JSON API (/api/v1) và /health.

Giao diện nằm ở ứng dụng riêng (frontend/), gọi vào đây qua HTTP.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db import session
from pipelines.coverage_sync import automatic_sync


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    session.open_pool()
    try:
        with automatic_sync():
            yield
    finally:
        session.close_pool()


def create_app() -> FastAPI:
    setup_logging(get_settings().log_level)
    app = FastAPI(title="VietMarket Map API", version="0.4.0", lifespan=lifespan)
    app.include_router(api_router)

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        session.query_one("SELECT 1 AS ok")
        return {"status": "ok"}

    return app


app = create_app()
