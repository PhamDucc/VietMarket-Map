"""Mua gói qua VNPay sandbox: tạo đơn, nhận người dùng quay về, chuyển tiếp IPN, trang biên nhận.

Chữ ký, giá và việc mở gói do backend quyết định.
"""

import logging
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from app.account import PRIVATE, Api, client_ip, page, pricing_page
from app.api_client import AccessDenied, BackendClient, BackendError

log = logging.getLogger(__name__)
router = APIRouter(include_in_schema=False)


def _go(url: str) -> Response:
    return RedirectResponse(url, 303, headers=PRIVATE)


def review(request: Request, api: BackendClient, error: str = "") -> Response:
    """Xem lại dịch vụ, thời hạn, giá và điều khoản trước khi đặt đơn."""
    viewer, table = api.access(), api.plans()
    if not viewer["user"]:
        return _go("/login?next=/checkout")
    plan = next((p for p in table["plans"] if p["id"] == "pro"), None)
    if not table["payment_open"] or viewer["plan"] == "business" or not plan:
        return _go("/pricing")
    ctx = {"viewer": viewer, "table": table, "plan": plan, "error": error}
    return page(request, "checkout.html", ctx, 400 if error else 200)


@router.get("/checkout", response_class=HTMLResponse)
def checkout_page(request: Request, api: Api) -> Response:
    return review(request, api)


@router.post("/checkout", response_class=HTMLResponse)
def checkout(
    request: Request,
    api: Api,
    plan: Annotated[str, Form()] = "pro",
    agree: Annotated[bool, Form()] = False,
) -> Response:
    if not agree:
        return review(request, api, "Cần đồng ý với điều khoản trước khi thanh toán.")
    try:
        order, error = api.create_payment(plan, client_ip(request))
    except AccessDenied:
        return _go("/login?next=/checkout")
    return _go(order["pay_url"]) if order else pricing_page(request, api, error=error)


@router.get("/payment/ipn")
def ipn(request: Request, api: Api) -> Response:
    """Địa chỉ đăng ký với VNPay làm IPN URL."""
    try:
        return JSONResponse(api.payment_ipn(request.url.query), headers=PRIVATE)
    except BackendError:
        log.warning("Không chuyển được IPN tới backend")
    # VNPay gọi lại sau khi nhận mã 99
    return JSONResponse({"RspCode": "99", "Message": "Unknown error"}, headers=PRIVATE)


@router.get("/payment/return", response_class=HTMLResponse)
def returned(request: Request, api: Api) -> Response:
    ref = api.payment_return(request.url.query)
    # Chuyển sang trang đơn để địa chỉ không còn tham số thanh toán
    return _go(f"/orders/{ref}") if ref else page(request, "order.html", {"order": None}, 400)


def _order(request: Request, api: Api, ref: str, check: bool) -> Response:
    try:
        order, error = api.payment(ref, check)
        viewer = api.access()
    except AccessDenied:
        return _go(f"/login?next=/orders/{quote(ref, safe='')}")
    if not order:
        return page(request, "order.html", {"order": None, "error": error}, 404)
    return page(request, "order.html", {"order": order, "error": error, "viewer": viewer})


@router.get("/orders/{ref}", response_class=HTMLResponse)
def order_page(request: Request, api: Api, ref: str) -> Response:
    return _order(request, api, ref, check=False)


@router.post("/orders/{ref}", response_class=HTMLResponse)
def check_order(request: Request, api: Api, ref: str) -> Response:
    return _order(request, api, ref, check=True)
