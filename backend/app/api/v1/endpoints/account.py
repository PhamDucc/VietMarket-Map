from typing import Annotated, Any

from fastapi import APIRouter, Header, Request

from app.schemas.account import (
    AccessOut,
    Credentials,
    PasswordChange,
    PasswordCheck,
    PlansOut,
    Registration,
    SessionOut,
)
from app.services import accounts, payments, plans

router = APIRouter(tags=["account"])
ClientIp = Annotated[str | None, Header(alias="X-Client-IP", max_length=64)]


def client_address(request: Request, forwarded: str | None) -> str:
    # Frontend gọi thay trình duyệt nên gửi kèm địa chỉ thật; giới hạn theo email không phụ thuộc giá trị này
    return forwarded or (request.client.host if request.client else "unknown")


@router.post("/account/register", response_model=SessionOut, status_code=201)
def register(body: Registration, request: Request, client_ip: ClientIp = None) -> dict[str, Any]:
    return accounts.register(
        body.email, body.password, body.policy_version, client_address(request, client_ip)
    )


@router.post("/account/login", response_model=SessionOut)
def login(body: Credentials, request: Request, client_ip: ClientIp = None) -> dict[str, Any]:
    return accounts.login(body.email, body.password, client_address(request, client_ip))


@router.post("/account/logout", status_code=204)
def logout(token: plans.Token) -> None:
    accounts.logout(token)


@router.post("/account/password", status_code=204, summary="Đổi mật khẩu, đăng xuất thiết bị khác")
def change_password(body: PasswordChange, token: plans.Token) -> None:
    accounts.change_password(token, body.password, body.new_password)


@router.post("/account/delete", status_code=204, summary="Xóa hẳn tài khoản và dữ liệu đi kèm")
def delete_account(body: PasswordCheck, token: plans.Token) -> None:
    accounts.delete(token, body.password)


@router.get("/account/access", response_model=AccessOut, summary="Gói và quyền của người đang gọi")
def access(token: plans.Token) -> dict[str, Any]:
    return plans.access(token)


@router.get("/plans", response_model=PlansOut, summary="Bảng gói dịch vụ")
def plan_table() -> dict[str, Any]:
    return {
        "enforced": plans.get_settings().plans_enforced,
        "payment_open": payments.is_open(),
        "period_days": plans.PERIOD_DAYS,
        "price_note": plans.PRICE_NOTE,
        "features": [{"id": k, "name": v} for k, v in plans.FEATURES.items()],
        "plans": [
            {
                "id": k,
                "name": p.name,
                "price_vnd": p.price_vnd,
                "summary": p.summary,
                "features": list(p.features),
                "daily_site_tools": p.daily_site_tools,
                "max_projects": p.max_projects,
            }
            for k, p in plans.PLANS.items()
        ],
    }
