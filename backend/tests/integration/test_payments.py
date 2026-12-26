"""Thanh toán VNPay với khóa giả: chữ ký tính lại độc lập, không gọi ra mạng."""

import hashlib
import hmac
import threading
from urllib.parse import parse_qs, quote_plus, urlsplit

import psycopg
import pytest
import requests
from pydantic import SecretStr

from app.core.config import get_settings
from app.services import vnpay
from tests.integration.test_accounts import auth, new_email
from tests.seed import TEST_PASSWORD

pytestmark = pytest.mark.db
SECRET, TMN = "khoa-gia-cho-test", "TESTTMN1"


@pytest.fixture(autouse=True)
def gateway(client, db_url, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "plans_enforced", True)
    monkeypatch.setattr(s, "vnpay_tmn_code", TMN)
    monkeypatch.setattr(s, "vnpay_hash_secret", SecretStr(SECRET))
    monkeypatch.setattr(s, "public_url", "https://vmm.example.test/")

    def offline(*a, **k):
        raise requests.ConnectionError

    monkeypatch.setattr(vnpay.requests, "post", offline)
    with psycopg.connect(db_url) as conn:
        conn.execute("DELETE FROM auth_attempts")


@pytest.fixture
def buyer(client):
    email = new_email()
    client.post("/api/v1/account/register", json={"email": email, "password": TEST_PASSWORD, "consent": True})
    return auth(client, email)


def mac(text: str) -> str:
    return hmac.new(SECRET.encode(), text.encode(), hashlib.sha512).hexdigest()


def signed(**fields) -> str:
    text = "&".join(f"vnp_{k}={quote_plus(str(v))}" for k, v in sorted(fields.items()))
    return f"{text}&vnp_SecureHash={mac(text)}"


def result(ref: str, code: str = "00", **change) -> str:
    fields = {
        "Amount": 14_900_000,
        "BankCode": "NCB",
        "OrderInfo": "Goi Pro 30 ngay",
        "ResponseCode": code,
        "TmnCode": TMN,
        "TransactionNo": "14422574",
        "TransactionStatus": "00" if code == "00" else "02",
        "TxnRef": ref,
    }
    return signed(**{**fields, **change})


def buy(client, head) -> dict:
    r = client.post("/api/v1/payments", json={"plan": "pro"}, headers=head)
    assert r.status_code == 201, r.text
    return r.json()


def ipn(client, query: str) -> str:
    r = client.post("/api/v1/payments/vnpay/ipn", json={"query": query})
    assert r.status_code == 200
    return r.json()["RspCode"]


def plan(client, head) -> str:
    return client.get("/api/v1/account/access", headers=head).json()["plan"]


def order(client, head, ref: str) -> dict:
    return client.get(f"/api/v1/payments/{ref}", headers=head).json()


def gateway_reply(monkeypatch, ref: str, **change):
    """VNPay trả lời lệnh tra cứu; ký theo đúng thứ tự trường trong tài liệu."""
    data = {
        "ResponseId": "r1",
        "Command": "querydr",
        "ResponseCode": "00",
        "Message": "QueryDR Success",
        "TmnCode": TMN,
        "TxnRef": ref,
        "Amount": "14900000",
        "BankCode": "NCB",
        "PayDate": "20261227101500",
        "TransactionNo": "14422574",
        "TransactionType": "01",
        "TransactionStatus": "00",
        "OrderInfo": "Goi Pro",
        "PromotionCode": "",
        "PromotionAmount": "",
    } | {k: v for k, v in change.items() if k != "tamper"}
    body = {f"vnp_{k}": v for k, v in data.items()} | {"vnp_SecureHash": mac("|".join(data.values()))}
    body |= change.get("tamper", {})
    sent = []

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return body

    def post(url, json, timeout):
        sent.append(json)
        return Reply()

    monkeypatch.setattr(vnpay.requests, "post", post)
    return sent


def test_pay_url_uses_server_price_and_valid_signature(client, buyer):
    made = buy(client, buyer)
    url = urlsplit(made["pay_url"])
    assert url.netloc == "sandbox.vnpayment.vn" and url.scheme == "https"
    text, _, signature = url.query.partition("&vnp_SecureHash=")
    assert signature == mac(text)
    q = {k: v[0] for k, v in parse_qs(url.query).items()}
    assert q["vnp_Amount"] == "14900000" and q["vnp_TxnRef"] == made["ref"]
    assert q["vnp_ReturnUrl"] == "https://vmm.example.test/payment/return"
    assert len(q["vnp_CreateDate"]) == 14 and q["vnp_ExpireDate"] > q["vnp_CreateDate"]
    assert q["vnp_OrderInfo"].isascii() and SECRET not in made["pay_url"]
    assert order(client, buyer, made["ref"])["status"] == "pending" and plan(client, buyer) == "free"


def test_browser_cannot_set_price_or_plan(client, buyer):
    for body in ({"plan": "pro", "amount_vnd": 1}, {"plan": "business"}, {"plan": "free"}):
        assert client.post("/api/v1/payments", json=body, headers=buyer).status_code == 422
    assert client.post("/api/v1/payments", json={"plan": "pro"}).status_code == 401


def test_payment_opens_the_blocked_feature_once(client, buyer):
    def custom():
        body = {"weights": {"competition": 0}}
        return client.post("/api/v1/scoring/rank", json=body, headers=buyer).status_code

    assert custom() == 403
    ref = buy(client, buyer)["ref"]
    assert ipn(client, result(ref)) == "00"
    assert custom() == 200
    assert [ipn(client, result(ref)) for _ in range(3)] == ["02"] * 3
    me = client.get("/api/v1/account/access", headers=buyer).json()
    assert [p["source"] for p in me["periods"]] == ["payment"]
    paid = order(client, buyer, ref)
    assert (
        paid["status"] == "paid" and paid["transaction_no"] == "14422574" and paid["ends_at"] == me["ends_at"]
    )


def test_renewal_extends(client, buyer):
    refs = [buy(client, buyer)["ref"] for _ in range(2)]
    assert [ipn(client, result(r)) for r in refs] == ["00", "00"]
    first, second = (order(client, buyer, r) for r in refs)
    assert second["starts_at"] == first["ends_at"]


def test_parallel_ipn_and_parallel_orders_lose_nothing(client, buyer):
    refs = [buy(client, buyer)["ref"] for _ in range(3)]
    codes: list[str] = []
    calls = [
        threading.Thread(target=lambda r=r: codes.append(ipn(client, result(r))))
        for r in refs
        for _ in range(3)
    ]
    for t in calls:
        t.start()
    for t in calls:
        t.join()
    assert sorted(codes) == ["00"] * 3 + ["02"] * 6
    periods = client.get("/api/v1/account/access", headers=buyer).json()["periods"][::-1]
    assert len(periods) == 3
    assert all(a["ends_at"] == b["starts_at"] for a, b in zip(periods, periods[1:], strict=False))


def test_bad_ipn_changes_nothing(client, buyer):
    ref = buy(client, buyer)["ref"]
    good = result(ref)
    assert ipn(client, good.replace("Amount=14900000", "Amount=100")) == "97"
    assert ipn(client, good[:-1] + ("0" if good[-1] != "0" else "1")) == "97"
    assert ipn(client, good.split("&vnp_SecureHash")[0]) == "97"
    assert ipn(client, good + "&vnp_TxnRef=KHAC") == "97"
    assert ipn(client, good + "&vnp_SecureHash=%C4%91") == "97"
    assert ipn(client, "") == "97"
    assert ipn(client, result(ref, TmnCode="KHACTMN1")) == "97"
    assert ipn(client, result(ref, Amount=100)) == "04"
    assert ipn(client, result("KHONGCO")) == "01"
    assert order(client, buyer, ref)["status"] == "pending" and plan(client, buyer) == "free"


def test_cancelled_order(client, buyer):
    ref = buy(client, buyer)["ref"]
    assert ipn(client, result(ref, "24")) == "00"
    assert ipn(client, result(ref, "24")) == "02"
    got = order(client, buyer, ref)
    assert got["status"] == "failed" and "hủy" in got["message"] and plan(client, buyer) == "free"


def test_response_code_alone_is_not_success(client, buyer):
    ref = buy(client, buyer)["ref"]
    assert ipn(client, result(ref, TransactionStatus="02")) == "00"
    assert order(client, buyer, ref)["status"] == "failed" and plan(client, buyer) == "free"


def test_expired_order_still_accepts_late_payment(client, buyer, db_url):
    ref = buy(client, buyer)["ref"]
    with psycopg.connect(db_url) as conn:
        conn.execute("UPDATE payments SET expires_at = now() - interval '1 minute' WHERE ref=%s", (ref,))
    assert order(client, buyer, ref)["status"] == "expired"
    assert ipn(client, result(ref)) == "00"
    assert order(client, buyer, ref)["status"] == "paid"


def go_back(client, query: str):
    return client.post("/api/v1/payments/vnpay/return", json={"query": query})


def test_signed_return_is_used_when_vnpay_cannot_be_asked(client, buyer):
    ref = buy(client, buyer)["ref"]
    cancelled = result(ref, "24")
    # Sửa kết quả hủy thành thành công, hoặc tự ký bằng khóa khác: không mở gói
    forged = cancelled.replace("ResponseCode=24", "ResponseCode=00").replace("Status=02", "Status=00")
    assert go_back(client, forged).status_code == 400
    assert go_back(client, result(ref, TmnCode="KHACTMN1")).status_code == 400
    go_back(client, result(ref, Amount=100))
    assert order(client, buyer, ref)["status"] == "pending" and plan(client, buyer) == "free"
    for _ in range(3):
        assert go_back(client, result(ref)).json() == {"ref": ref}
    assert ipn(client, result(ref)) == "02"
    me = client.get("/api/v1/account/access", headers=buyer).json()
    assert me["plan"] == "pro" and len(me["periods"]) == 1


def test_sandbox_lookup_outage_falls_back_to_signed_return(client, buyer, monkeypatch):
    ref = buy(client, buyer)["ref"]

    class Broken:  # đúng nội dung sandbox trả ngày 27/12/2026: không có chữ ký
        def raise_for_status(self):
            pass

        def json(self):
            return {"vnp_ResponseCode": "99", "vnp_Message": "Unexpected error"}

    monkeypatch.setattr(vnpay.requests, "post", lambda *a, **k: Broken())
    client.post(f"/api/v1/payments/{ref}/check", headers=buyer)
    assert plan(client, buyer) == "free"
    go_back(client, result(ref))
    assert plan(client, buyer) == "pro"


@pytest.mark.parametrize("change", [{"TransactionStatus": "01"}, {"ResponseCode": "91"}, {"Amount": "100"}])
def test_vnpay_answer_wins_over_signed_return(client, buyer, monkeypatch, change):
    ref = buy(client, buyer)["ref"]
    gateway_reply(monkeypatch, ref, **change)
    go_back(client, result(ref))
    assert order(client, buyer, ref)["status"] == "pending" and plan(client, buyer) == "free"


def test_return_page_asks_vnpay(client, buyer, monkeypatch):
    ref = buy(client, buyer)["ref"]
    sent = gateway_reply(monkeypatch, ref)
    go_back(client, result(ref))
    assert plan(client, buyer) == "pro" and ipn(client, result(ref)) == "02"
    fields = [
        "RequestId",
        "Version",
        "Command",
        "TmnCode",
        "TxnRef",
        "TransactionDate",
        "CreateDate",
        "IpAddr",
        "OrderInfo",
    ]
    assert sent[0]["vnp_SecureHash"] == mac("|".join(sent[0]["vnp_" + f] for f in fields))


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"TransactionStatus": "01"}, "pending"),
        ({"ResponseCode": "91"}, "pending"),
        ({"Amount": "100"}, "pending"),
        ({"TransactionType": "02"}, "pending"),
        ({"TxnRef": "KHAC"}, "pending"),
        ({"tamper": {"vnp_SecureHash": "0" * 128}}, "pending"),
        ({"TransactionStatus": "02"}, "failed"),
    ],
)
def test_check_trusts_only_a_verified_success(client, buyer, monkeypatch, change, status):
    ref = buy(client, buyer)["ref"]
    gateway_reply(monkeypatch, ref, **change)
    r = client.post(f"/api/v1/payments/{ref}/check", headers=buyer)
    assert r.status_code == 200 and r.json()["status"] == status and plan(client, buyer) == "free"


def test_orders_are_private(client, buyer):
    ref = buy(client, buyer)["ref"]
    other = auth(client, "free@example.test")
    assert client.get(f"/api/v1/payments/{ref}", headers=other).status_code == 404
    assert client.post(f"/api/v1/payments/{ref}/check", headers=other).status_code == 404
    assert client.get(f"/api/v1/payments/{ref}").status_code == 401
    assert ref not in client.get("/api/v1/payments", headers=other).text
    assert [o["ref"] for o in client.get("/api/v1/payments", headers=buyer).json()] == [ref]


def test_order_creation_is_limited(client, buyer):
    codes = [
        client.post("/api/v1/payments", json={"plan": "pro"}, headers=buyer).status_code for _ in range(11)
    ]
    assert codes == [201] * 10 + [429]


@pytest.mark.parametrize(
    ("name", "value"), [("vnpay_tmn_code", ""), ("vnpay_hash_secret", None), ("plans_enforced", False)]
)
def test_closed_without_keys(client, buyer, monkeypatch, name, value):
    assert client.get("/api/v1/plans").json()["payment_open"] is True
    monkeypatch.setattr(get_settings(), name, value)
    assert client.get("/api/v1/plans").json()["payment_open"] is False
    assert client.post("/api/v1/payments", json={"plan": "pro"}, headers=buyer).status_code == 409
    if name != "plans_enforced":
        assert ipn(client, result("BATKY")) == "97"
