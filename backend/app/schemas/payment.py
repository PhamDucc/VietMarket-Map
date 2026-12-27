"""Vào/ra của API thanh toán."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PaymentIn(BaseModel):
    # Không nhận giá: giá lấy từ bảng gói trên máy chủ
    model_config = ConfigDict(extra="forbid")
    plan: Literal["pro"]


class PaymentCreated(BaseModel):
    ref: str
    pay_url: str


class GatewayQuery(BaseModel):
    """Chuỗi truy vấn nguyên văn VNPay gửi tới frontend."""

    model_config = ConfigDict(extra="forbid")
    query: str = Field(max_length=4000)


class IpnReply(BaseModel):
    RspCode: str
    Message: str


class ReturnOut(BaseModel):
    ref: str


class PaymentOut(BaseModel):
    ref: str
    plan: str
    plan_name: str
    days: int
    amount_vnd: int
    status: Literal["pending", "paid", "failed", "expired"]
    message: str
    transaction_no: str | None
    bank_code: str | None
    created_at: datetime
    expires_at: datetime
    paid_at: datetime | None
    starts_at: datetime | None
    ends_at: datetime | None
