"""Mua gói qua VNPay sandbox.

Gói chỉ được mở theo dữ liệu có chữ ký của VNPay: IPN, API tra cứu do máy chủ chủ động gọi, hoặc khi tra cứu
không dùng được thì kết quả đã ký trên địa chỉ quay về (cùng khóa và cách ký với IPN, người dùng không tự tạo được).
"""

import ipaddress
import logging
import secrets
from datetime import datetime
from typing import Any

from fastapi import HTTPException

from app.core.config import get_settings
from app.db.session import Row
from app.repositories import accounts as account_repo
from app.repositories import payments as repo
from app.services import accounts, plans, vnpay

log = logging.getLogger(__name__)

EXPIRE_MINUTES = 15
CREATE_LIMIT, CHECK_LIMIT, LIMIT_MINUTES = 10, 10, 15
MESSAGES = {
    "07": "Ngân hàng đã trừ tiền nhưng giao dịch bị nghi ngờ, cần VNPay xác minh.",
    "09": "Thẻ hoặc tài khoản chưa đăng ký Internet Banking.",
    "10": "Xác thực thông tin thẻ sai quá số lần cho phép.",
    "11": "Đã hết thời gian chờ thanh toán.",
    "12": "Thẻ hoặc tài khoản bị khóa.",
    "13": "Sai mã xác thực OTP.",
    "24": "Bạn đã hủy giao dịch.",
    "51": "Tài khoản không đủ số dư.",
    "65": "Tài khoản đã vượt hạn mức giao dịch trong ngày.",
    "75": "Ngân hàng đang bảo trì.",
    "79": "Sai mật khẩu thanh toán quá số lần cho phép.",
}


def is_open() -> bool:
    return get_settings().plans_enforced and vnpay.configured()


def _user(token: str) -> Row:
    user = accounts.user_of(token)
    if not user:
        detail = {"code": "login_required", "feature": "payment", "message": "Cần đăng nhập để thanh toán."}
        raise HTTPException(401, detail)
    return user


def _limit(key: str, limit: int) -> None:
    if not account_repo.record_attempt(key, limit, LIMIT_MINUTES):
        raise HTTPException(429, f"Thử quá nhiều lần. Đợi {LIMIT_MINUTES} phút rồi thử lại.")


def _ip(value: str) -> str:
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return "127.0.0.1"


def _view(order: Row) -> dict[str, Any]:
    message = ""
    if order["state"] == "failed":
        message = MESSAGES.get(order["response_code"], "Giao dịch không thành công.")
    return {
        **order,
        "status": order["state"],
        "plan_name": plans.PLANS[order["plan"]].name,
        "message": message,
    }


def create(token: str, plan_id: str, client_ip: str) -> dict[str, str]:
    user = _user(token)
    if not is_open():
        raise HTTPException(409, "Chưa mở thanh toán trên bản cài này.")
    price = plans.PLANS[plan_id].price_vnd
    assert price
    if plans.current_plan(user["id"])[0] == "business":
        raise HTTPException(409, "Bạn đang dùng gói Doanh nghiệp, đã có mọi tính năng của gói Pro.")
    _limit(f"pay:{user['id']}", CREATE_LIMIT)
    ref = f"VMM{datetime.now(vnpay.VIETNAM):%y%m%d}{secrets.token_hex(6).upper()}"
    order = repo.create(ref, user["id"], plan_id, plans.PERIOD_DAYS, price, EXPIRE_MINUTES)
    return {"ref": ref, "pay_url": vnpay.pay_url(order, _ip(client_ip))}


def _settle(order: Row, data: dict[str, str], code: str) -> bool:
    """Ghi kết quả đã xác thực. False nếu đơn đã được ghi trước đó."""
    if code == "00":
        changed = repo.mark_paid(
            order["ref"], code, data.get("vnp_TransactionNo", ""), data.get("vnp_BankCode", "")
        )
    else:
        changed = repo.mark_failed(order["ref"], code)
    if changed:
        log.info("Đơn %s: VNPay trả mã %s", order["ref"], code)
    return changed


def _amount_ok(order: Row, data: dict[str, str]) -> bool:
    return data.get("vnp_Amount") == str(order["amount_vnd"] * 100)


def _result_code(data: dict[str, str]) -> str:
    """ "00" chỉ khi cả mã phản hồi lẫn trạng thái giao dịch đều thành công."""
    response, status = data.get("vnp_ResponseCode", ""), data.get("vnp_TransactionStatus", "")
    return response if response != "00" else ("00" if status == "00" else status or "99")


def ipn(query: str) -> dict[str, str]:
    """Trả lời theo quy ước của VNPay; mã khác 00 và 02 thì VNPay sẽ gọi lại."""
    data = vnpay.verified(query) if vnpay.configured() else None
    if data is None:
        return {"RspCode": "97", "Message": "Invalid signature"}
    order = repo.find(data.get("vnp_TxnRef", ""))
    if not order:
        return {"RspCode": "01", "Message": "Order not found"}
    if not _amount_ok(order, data):
        return {"RspCode": "04", "Message": "Invalid amount"}
    if not _settle(order, data, _result_code(data)):
        return {"RspCode": "02", "Message": "Order already confirmed"}
    return {"RspCode": "00", "Message": "Confirm Success"}


def _sync(order: Row) -> bool:
    """Hỏi VNPay khi chưa nhận được IPN, ví dụ khi chạy trên localhost. False nếu không có câu trả lời đáng tin."""
    if order["status"] == "paid":
        return True
    if not vnpay.configured():
        return False
    data = vnpay.ask(order)
    # Mã phản hồi ở đây là của lệnh tra cứu, kết quả thanh toán nằm ở TransactionStatus; 01 là chưa xong
    if not data:
        return False
    if data.get("vnp_ResponseCode") != "00" or data.get("vnp_TransactionType") != "01":
        return True
    status = data.get("vnp_TransactionStatus", "")
    if status not in ("", "01") and _amount_ok(order, data):
        _settle(order, data, status)
    return True


def returned(query: str) -> dict[str, str]:
    """Người dùng quay về từ VNPay. Báo thành công thì hỏi lại VNPay trước, hỏi được thì theo câu trả lời đó."""
    data = vnpay.verified(query) if vnpay.configured() else None
    order = repo.find(data.get("vnp_TxnRef", "")) if data else None
    if not data or not order:
        raise HTTPException(400, "Không xác minh được kết quả thanh toán.")
    code = _result_code(data)
    if code != "00":
        _settle(order, data, code)
    elif (
        account_repo.record_attempt(f"query:{order['ref']}", CHECK_LIMIT, LIMIT_MINUTES)
        and not _sync(order)
        and _amount_ok(order, data)
    ):
        log.warning("Đơn %s: không tra cứu được, dùng kết quả có chữ ký trên địa chỉ quay về", order["ref"])
        _settle(order, data, code)
    return {"ref": order["ref"]}


def _own(token: str, ref: str) -> Row:
    user, order = _user(token), repo.find(ref)
    # Đơn của người khác trả lời giống đơn không tồn tại
    if not order or order["user_id"] != user["id"]:
        raise HTTPException(404, "Không tìm thấy đơn này.")
    return order


def get(token: str, ref: str) -> dict[str, Any]:
    return _view(_own(token, ref))


def check(token: str, ref: str) -> dict[str, Any]:
    order = _own(token, ref)
    _limit(f"query:{ref}", CHECK_LIMIT)
    _sync(order)
    return get(token, ref)


def history(token: str) -> list[dict[str, Any]]:
    return [_view(row) for row in repo.of_user(_user(token)["id"])]
