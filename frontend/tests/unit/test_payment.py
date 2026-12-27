"""Trang mua gói, biên nhận và cổng nhận IPN, với backend giả."""

import json

import httpx
import pytest

from tests.unit.test_account import backend as account_backend
from tests.unit.test_account import denied, sign_in
from tests.unit.test_routes import _client

PAY_URL = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html?vnp_TxnRef=VMM1"
ORDER = {
    "ref": "VMM1",
    "plan": "pro",
    "plan_name": "Pro",
    "days": 30,
    "amount_vnd": 149000,
    "status": "pending",
    "message": "",
    "transaction_no": None,
    "bank_code": None,
    "created_at": "2026-12-27T01:00:00+00:00",
    "expires_at": "2026-12-27T01:15:00+00:00",
    "paid_at": None,
    "starts_at": None,
    "ends_at": None,
}
PAID = ORDER | {
    "status": "paid",
    "transaction_no": "14422574",
    "bank_code": "NCB",
    "paid_at": "2026-12-27T01:05:00+00:00",
    "starts_at": "2026-12-27T01:05:00+00:00",
    "ends_at": "2027-01-26T01:05:00+00:00",
}
PLANS = {
    "enforced": True,
    "payment_open": True,
    "period_days": 30,
    "price_note": "Giá đề xuất",
    "features": [{"id": "export", "name": "Xuất báo cáo"}],
    "plans": [
        {
            "id": "pro",
            "name": "Pro",
            "price_vnd": 149000,
            "summary": "",
            "features": ["export"],
            "daily_site_tools": None,
        }
    ],
}


def backend(request: httpx.Request) -> httpx.Response:
    path = request.url.path.removeprefix("/api/v1")
    if path == "/plans":
        return httpx.Response(200, json=PLANS)
    if path == "/payments/vnpay/ipn":
        query = json.loads(request.content)["query"]
        if query == "loi=1":
            return httpx.Response(500)
        return httpx.Response(200, json={"RspCode": "00", "Message": query})
    if path == "/payments/vnpay/return":
        ok = "hop-le" in json.loads(request.content)["query"]
        return httpx.Response(200, json={"ref": "VMM1"}) if ok else httpx.Response(400, json={"detail": "x"})
    if path.startswith("/payments"):
        if "authorization" not in request.headers:
            return denied(401, "login_required", "payment")
        if path == "/payments" and request.method == "POST":
            assert json.loads(request.content) == {"plan": "pro"} and request.headers["x-client-ip"]
            return httpx.Response(201, json={"ref": "VMM1", "pay_url": PAY_URL})
        if path == "/payments":
            return httpx.Response(200, json=[PAID])
        if path == "/payments/VMM1":
            return httpx.Response(200, json=ORDER)
        if path == "/payments/VMM2":
            return httpx.Response(200, json=PAID | {"ref": "VMM2"})
        if path == "/payments/VMM1/check":
            return httpx.Response(429, json={"detail": "Thử quá nhiều lần."})
        return httpx.Response(404, json={"detail": "x"})
    return account_backend(request)


@pytest.fixture
def client():
    yield from _client(backend)


def test_checkout_goes_to_vnpay_or_login(client):
    assert 'href="/checkout"' in client.get("/pricing").text
    agreed = {"plan": "pro", "agree": "true"}
    for r in (
        client.get("/checkout", follow_redirects=False),
        client.post("/checkout", data=agreed | {"amount": 1}, follow_redirects=False),
    ):
        assert r.status_code == 303 and r.headers["location"] == "/login?next=/checkout"
    sign_in(client)
    r = client.post("/checkout", data=agreed, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == PAY_URL
    assert client.post("/checkout", headers={"sec-fetch-site": "cross-site"}).status_code == 403


def test_order_is_reviewed_and_agreed_before_paying(client):
    sign_in(client)
    text = client.get("/checkout").text
    for wanted in (
        "149.000 đ",
        "30 ngày",
        "an@example.test",
        "Không tự gia hạn",
        'href="/terms"',
        'href="/refund"',
    ):
        assert wanted in text
    assert "checked" not in text
    r = client.post("/checkout", data={"plan": "pro"}, follow_redirects=False)
    assert r.status_code == 400 and "Cần đồng ý" in r.text


def test_checkout_page_is_closed_with_payment(client, monkeypatch):
    sign_in(client)
    monkeypatch.setitem(PLANS, "payment_open", False)
    assert client.get("/checkout", follow_redirects=False).headers["location"] == "/pricing"


def test_ipn_is_forwarded_verbatim(client):
    query = "vnp_Amount=100&vnp_OrderInfo=Goi+Pro%3A1"
    r = client.get("/payment/ipn?" + query)
    assert r.status_code == 200 and r.json() == {"RspCode": "00", "Message": query}
    failed = client.get("/payment/ipn?loi=1")
    assert failed.status_code == 200 and failed.json()["RspCode"] == "99"


def test_return_hides_gateway_parameters(client):
    r = client.get("/payment/return?vnp_x=hop-le", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/orders/VMM1"
    bad = client.get("/payment/return?vnp_x=sai")
    assert bad.status_code == 400 and "Không xác minh được" in bad.text


def test_order_pages(client):
    r = client.get("/orders/VMM1", follow_redirects=False)
    assert r.headers["location"] == "/login?next=/orders/VMM1"
    sign_in(client)
    assert "Đang chờ VNPay xác nhận" in client.get("/orders/VMM1").text
    assert "Thử quá nhiều lần" in client.post("/orders/VMM1").text
    paid = client.get("/orders/VMM2").text
    for text in ("Thanh toán thành công", "149.000 đ", "14422574", "08:05 27/12/2026", "thử nghiệm"):
        assert text in paid
    assert client.get("/orders/KHONGCO").status_code == 404
    assert "/orders/VMM1" in client.get("/account").text


def test_payment_api_is_not_proxied(client):
    assert client.get("/api/v1/payments").status_code == 404
    assert client.post("/api/v1/payments/vnpay/ipn", json={"query": ""}).status_code == 404
