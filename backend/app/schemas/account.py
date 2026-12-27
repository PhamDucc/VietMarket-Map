"""Vào/ra của API tài khoản và gói dịch vụ."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s.]+")


class Credentials(BaseModel):
    # hide_input_in_errors: lỗi ghi log không kèm mật khẩu
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL.fullmatch(value):
            raise ValueError("Email không hợp lệ")
        return value


class Registration(Credentials):
    password: str = Field(min_length=8, max_length=128)
    terms: Literal[True]  # điều khoản sử dụng
    consent: Literal[True]  # xử lý dữ liệu cá nhân, hỏi riêng với điều khoản
    # Phiên bản của nội dung đã hiện cho người dùng, để sau này biết họ đồng ý với bản nào
    policy_version: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class PasswordCheck(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    password: str = Field(min_length=1, max_length=128)


class PasswordChange(PasswordCheck):
    new_password: str = Field(min_length=8, max_length=128)


class SessionOut(BaseModel):
    token: str
    expires_at: datetime


class UserOut(BaseModel):
    email: str
    created_at: datetime


class Period(BaseModel):
    plan: str
    plan_name: str
    source: Literal["grant", "payment"]
    starts_at: datetime
    ends_at: datetime


class Usage(BaseModel):
    used: int
    limit: int | None


class AccessOut(BaseModel):
    """Người đang gọi được dùng gì. user = None là khách chưa đăng nhập."""

    enforced: bool
    user: UserOut | None
    plan: str
    plan_name: str
    ends_at: datetime | None
    features: list[str]
    site_tools: Usage
    periods: list[Period]


class PlanOut(BaseModel):
    id: str
    name: str
    price_vnd: int | None
    summary: str
    features: list[str]
    daily_site_tools: int | None
    max_projects: int | None


class FeatureOut(BaseModel):
    id: str
    name: str


class PlansOut(BaseModel):
    enforced: bool
    payment_open: bool
    period_days: int
    price_note: str
    features: list[FeatureOut]
    plans: list[PlanOut]
