"""Tạo ứng dụng FastAPI của backend: chỉ có JSON API (/api/v1) và /health.

Giao diện nằm ở ứng dụng riêng (frontend/), gọi vào đây qua HTTP.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.datafiles import DataStoreError
from app.core.internal_key import InternalKeyOnly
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
    s = get_settings()
    setup_logging(s.log_level)
    key = s.internal_api_key.get_secret_value() if s.internal_api_key else ""
    public = bool(key) or s.vercel  # backend có địa chỉ công khai: chỉ nhận yêu cầu có khóa, ẩn tài liệu API
    app = FastAPI(
        title="VietMarket Map API",
        version="0.4.0",
        lifespan=lifespan,
        openapi_url=None if public else "/openapi.json",
    )
    if public:
        app.add_middleware(InternalKeyOnly, key=key)
    app.include_router(api_router)

    @app.exception_handler(DataStoreError)
    def data_store_down(_: Request, e: DataStoreError) -> JSONResponse:
        logging.getLogger(__name__).error("%s", e)
        return JSONResponse({"detail": "Chưa tải được tệp dữ liệu. Thử lại sau ít phút."}, 503)

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        session.query_one("SELECT 1 AS ok")
        return {"status": "ok"}

    return app


app = create_app()
