"""Tạo ứng dụng frontend: trang Jinja2, mảnh HTMX /ui/*, tệp tĩnh và proxy /api/v1 tới backend."""

import html
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.types import Receive, Scope, Send

from app.account import SameOriginOnly
from app.account import router as account_router
from app.api_client import AccessDenied, BackendError, close_api
from app.config import get_settings
from app.payment import router as payment_router
from app.policies import router as policy_router
from app.projects import router as project_router
from app.routes import router, templates

STATIC_DIR = Path(__file__).parent / "static"


class CompressData(GZipMiddleware):
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["path"].startswith("/api/v1/")
            and scope["path"] not in {"/api/v1/coffee/report.pdf", "/api/v1/studio/report"}
        ):
            await super().__call__(scope, receive, send)
        else:
            await self.app(scope, receive, send)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    close_api()


def create_app() -> FastAPI:
    logging.basicConfig(
        level=get_settings().log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    app = FastAPI(title="VietMarket Map", version="0.4.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.add_middleware(CompressData, minimum_size=2048, compresslevel=3)
    app.add_middleware(SameOriginOnly)
    app.include_router(account_router)
    app.include_router(payment_router)
    app.include_router(project_router)
    app.include_router(policy_router)
    app.include_router(router)

    @app.exception_handler(AccessDenied)
    def access_denied(request: Request, e: AccessDenied) -> Response:
        # Mảnh HTMX: trả 200 để lời mời hiện đúng chỗ kết quả
        return templates.TemplateResponse(request, "partials/upgrade.html", {"denied": e.detail})

    @app.exception_handler(BackendError)
    def backend_down(request: Request, e: BackendError) -> Response:
        if request.url.path.startswith("/api/v1/"):
            return JSONResponse({"detail": "Backend không phản hồi."}, status_code=502)
        # HTMX không thay nội dung khi mã lỗi 5xx, nên trả 200 cho yêu cầu HTMX để người dùng thấy lỗi
        status = 200 if request.headers.get("HX-Request") else 502
        return HTMLResponse(f'<p class="error" role="alert">{html.escape(str(e))}</p>', status_code=status)

    @app.get("/health", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
