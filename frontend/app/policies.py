"""Ba trang chính sách. Nội dung ở templates/policies/; đổi nội dung thì đổi ui.POLICY_VERSION."""

from typing import Any

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from app.account import Api, page, viewer_of
from app.api_client import BackendClient, BackendError

router = APIRouter(include_in_schema=False)


def _policy(request: Request, api: BackendClient, name: str, **ctx: Any) -> Response:
    return page(request, f"policies/{name}.html", {"policy": name, "viewer": viewer_of(api), **ctx})


@router.get("/terms", response_class=HTMLResponse)
def terms(request: Request, api: Api) -> Response:
    return _policy(request, api, "terms")


@router.get("/privacy", response_class=HTMLResponse)
def privacy(request: Request, api: Api) -> Response:
    return _policy(request, api, "privacy")


@router.get("/refund", response_class=HTMLResponse)
def refund(request: Request, api: Api) -> Response:
    # Chính sách phải đọc được cả khi backend đang tắt; khi đó chỉ thiếu giá và số ngày
    try:
        table = api.plans()
    except (BackendError, httpx.HTTPStatusError):
        table = None
    return _policy(request, api, "refund", table=table)
