"""Giao tiếp với VNPay phiên bản 2.1.0, chỉ dùng máy chủ thử nghiệm (sandbox).

Tài liệu: https://sandbox.vnpayment.vn/apis/docs/thanh-toan-pay/pay.html
"""

import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode

import requests

from app.core.config import get_settings

log = logging.getLogger(__name__)

PAY_URL = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
QUERY_URL = "https://sandbox.vnpayment.vn/merchant_webapi/api/transaction"
VIETNAM = timezone(timedelta(hours=7))
QUERY_REPLY_FIELDS = [
    "ResponseId",
    "Command",
    "ResponseCode",
    "Message",
    "TmnCode",
    "TxnRef",
    "Amount",
    "BankCode",
    "PayDate",
    "TransactionNo",
    "TransactionType",
    "TransactionStatus",
    "OrderInfo",
    "PromotionCode",
    "PromotionAmount",
]


def configured() -> bool:
    s = get_settings()
    return bool(s.vnpay_tmn_code and s.vnpay_hash_secret)


def _sign(data: str) -> str:
    secret = get_settings().vnpay_hash_secret
    if not secret:
        raise RuntimeError("Chưa cấu hình VNPay")
    return hmac.new(secret.get_secret_value().encode(), data.encode(), hashlib.sha512).hexdigest()


def _same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.lower().encode(), b.lower().encode())


def _encode(params: dict[str, str]) -> str:
    return urlencode(sorted((k, v) for k, v in params.items() if v))


def _time(value: datetime) -> str:
    return value.astimezone(VIETNAM).strftime("%Y%m%d%H%M%S")


def pay_url(order: dict[str, Any], client_ip: str) -> str:
    s = get_settings()
    query = _encode(
        {
            "vnp_Version": "2.1.0",
            "vnp_Command": "pay",
            "vnp_TmnCode": s.vnpay_tmn_code,
            "vnp_Amount": str(order["amount_vnd"] * 100),
            "vnp_CurrCode": "VND",
            "vnp_TxnRef": order["ref"],
            "vnp_OrderInfo": f"VietMarket Map goi {order['plan']} {order['days']} ngay don {order['ref']}",
            "vnp_OrderType": "other",
            "vnp_Locale": "vn",
            "vnp_ReturnUrl": s.public_url.rstrip("/") + "/payment/return",
            "vnp_IpAddr": client_ip,
            "vnp_CreateDate": _time(order["created_at"]),
            "vnp_ExpireDate": _time(order["expires_at"]),
        }
    )
    return f"{PAY_URL}?{query}&vnp_SecureHash={_sign(query)}"


def verified(query: str) -> dict[str, str] | None:
    """Tham số VNPay gửi về (IPN hoặc trang quay về). None nếu chữ ký hay mã website sai."""
    pairs = [(k, v) for k, v in parse_qsl(query) if k.startswith("vnp_")]
    params = dict(pairs)
    if len(params) != len(pairs):
        return None
    signature = params.pop("vnp_SecureHash", "")
    params.pop("vnp_SecureHashType", None)
    ok = (
        _same(signature, _sign(_encode(params)))
        and params.get("vnp_TmnCode") == get_settings().vnpay_tmn_code
    )
    return params if ok else None


def ask(order: dict[str, Any]) -> dict[str, str] | None:
    """Hỏi thẳng VNPay kết quả một đơn. None khi không hỏi được hoặc trả lời không đáng tin."""
    s = get_settings()
    body = {
        "vnp_RequestId": secrets.token_hex(16),
        "vnp_Version": "2.1.0",
        "vnp_Command": "querydr",
        "vnp_TmnCode": s.vnpay_tmn_code,
        "vnp_TxnRef": order["ref"],
        "vnp_TransactionDate": _time(order["created_at"]),
        "vnp_CreateDate": _time(datetime.now(VIETNAM)),
        "vnp_IpAddr": "127.0.0.1",
        "vnp_OrderInfo": f"Tra cuu don {order['ref']}",
    }
    body["vnp_SecureHash"] = _sign("|".join(body.values()))
    try:
        r = requests.post(QUERY_URL, json=body, timeout=10)
        r.raise_for_status()
        reply = r.json()
        if not isinstance(reply, dict):
            raise ValueError("Phản hồi không phải đối tượng JSON")
    except (requests.RequestException, ValueError) as e:
        log.warning("Không tra cứu được đơn %s: %s", order["ref"], type(e).__name__)
        return None
    data = {k: "" if v is None else str(v) for k, v in reply.items()}
    signed = "|".join(data.get("vnp_" + k, "") for k in QUERY_REPLY_FIELDS)
    if not _same(data.get("vnp_SecureHash", ""), _sign(signed)) or data.get("vnp_TxnRef") != order["ref"]:
        log.warning("Trả lời tra cứu đơn %s không xác thực được", order["ref"])
        return None
    return data
