"""Tạo ứng dụng frontend: trang Jinja2, mảnh HTMX /ui/*, tệp tĩnh và proxy /api/v1 tới backend."""

import html
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.gzip import GZipMiddleware
from starlette.types import Receive, Scope, Send

from app import ui
from app.account import PRIVATE, SameOriginOnly
from app.account import router as account_router
from app.api_client import AccessDenied, BackendError, close_api
from app.config import get_settings
from app.payment import router as payment_router
from app.policies import router as policy_router
from app.projects import router as project_router
from app.routes import router, templates
from app.security import SecurityHeaders, secure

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


def wants_page(request: Request) -> bool:
    """Người dùng mở trang bằng trình duyệt, không phải API, mảnh HTMX hay tệp tĩnh."""
    return (
        "text/html" in request.headers.get("accept", "")
        and not request.headers.get("HX-Request")
        and not request.url.path.startswith(("/api/", "/ui/", "/static/"))
    )


def error_page(request: Request, status: int, title: str, message: str, retry: bool = False) -> Response:
    ctx = {"status": status, "title": title, "message": message, "retry": retry}
    return templates.TemplateResponse(request, "error.html", ctx, status_code=status, headers=PRIVATE)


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
    app.add_middleware(SecurityHeaders)
    app.include_router(account_router)
    app.include_router(payment_router)
    app.include_router(project_router)
    app.include_router(policy_router)
    app.include_router(router)

    @app.exception_handler(AccessDenied)
    def access_denied(request: Request, e: AccessDenied) -> Response:
        # Mảnh HTMX: trả 200 để lời mời hiện đúng chỗ kết quả
        return templates.TemplateResponse(request, "partials/upgrade.html", {"denied": e.detail})

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, e: HTTPException) -> Response:
        if not wants_page(request):
            return await http_exception_handler(request, e)
        if e.status_code == 404:
            title, message = "Không tìm thấy trang", "Đường dẫn sai hoặc trang không còn nữa."
        else:
            title, message = "Không mở được trang này", "Yêu cầu không hợp lệ hoặc không được phép."
        return error_page(request, e.status_code, title, message, retry=e.status_code >= 500)

    @app.exception_handler(Exception)
    def unexpected(request: Request, e: Exception) -> Response:
        # Lỗi gốc vẫn được máy chủ ghi vào log; trang không hiện chi tiết kỹ thuật
        message = "Lỗi này do máy chủ, không phải do bạn. Đợi một chút rồi thử lại."
        response = (
            error_page(request, 500, "Trang đang gặp lỗi", message, retry=True)
            if wants_page(request)
            else JSONResponse({"detail": "Máy chủ gặp lỗi."}, status_code=500)
        )
        # Starlette xử lý lỗi này bên ngoài middleware nên phải gắn tiêu đề tại đây
        secure(response.headers)
        return response

    @app.exception_handler(BackendError)
    def backend_down(request: Request, e: BackendError) -> Response:
        if request.url.path.startswith("/api/v1/"):
            return JSONResponse({"detail": "Backend không phản hồi."}, status_code=502)
        if wants_page(request):
            message = "Máy chủ dữ liệu chưa phản hồi. Đợi khoảng một phút rồi thử lại."
            return error_page(request, 502, "Chưa tải được dữ liệu", message, retry=True)
        # HTMX không thay nội dung khi mã lỗi 5xx, nên trả 200 cho yêu cầu HTMX để người dùng thấy lỗi
        status = 200 if request.headers.get("HX-Request") else 502
        return HTMLResponse(f'<p class="error" role="alert">{html.escape(str(e))}</p>', status_code=status)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> RedirectResponse:
        """Trình duyệt và công cụ tìm kiếm tự hỏi địa chỉ này khi mở thứ không phải trang HTML, ví dụ PDF."""
        return RedirectResponse(ui.asset("img/favicon.ico"), 308)

    @app.get("/health", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
