from typing import Any

from fastapi import APIRouter, Request

from app.api.v1.endpoints.account import ClientIp, client_address
from app.schemas.payment import GatewayQuery, IpnReply, PaymentCreated, PaymentIn, PaymentOut, ReturnOut
from app.services import payments
from app.services.plans import Token

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("", response_model=PaymentCreated, status_code=201, summary="Tạo đơn và đường dẫn VNPay")
def create(body: PaymentIn, token: Token, request: Request, client_ip: ClientIp = None) -> dict[str, str]:
    return payments.create(token, body.plan, client_address(request, client_ip))


@router.get("", response_model=list[PaymentOut])
def history(token: Token) -> list[dict[str, Any]]:
    return payments.history(token)


@router.post("/vnpay/ipn", response_model=IpnReply, summary="VNPay báo kết quả cho máy chủ")
def ipn(body: GatewayQuery) -> dict[str, str]:
    return payments.ipn(body.query)


@router.post("/vnpay/return", response_model=ReturnOut, summary="Người dùng quay về từ VNPay")
def returned(body: GatewayQuery) -> dict[str, str]:
    return payments.returned(body.query)


@router.get("/{ref}", response_model=PaymentOut)
def detail(ref: str, token: Token) -> dict[str, Any]:
    return payments.get(token, ref)


@router.post("/{ref}/check", response_model=PaymentOut, summary="Hỏi lại VNPay về đơn đang chờ")
def check(ref: str, token: Token) -> dict[str, Any]:
    return payments.check(token, ref)
