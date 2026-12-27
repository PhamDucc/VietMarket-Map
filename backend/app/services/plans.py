"""Gói dịch vụ: gói nào mở tính năng nào. Mọi kiểm tra quyền của API đi qua đây."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException

from app.core.config import get_settings
from app.db.session import Row
from app.repositories import accounts as repo
from app.services import accounts

SITE_TOOLS = "site_tools"
PROJECTS = "projects"
FEATURES = {
    SITE_TOOLS: "Gợi ý địa điểm và vùng phục vụ",
    PROJECTS: "Lưu và mở lại dự án",
    "custom_weights": "Đổi trọng số xếp hạng",
    "site_compare": "So sánh mặt bằng trong trang Phân tích",
    "export": "Xuất báo cáo PDF, Excel, CSV",
}
PERIOD_DAYS = 30  # mỗi lần mua; không tự gia hạn
PRICE_NOTE = "Giá áp dụng cho bản thử nghiệm, chưa kiểm chứng với khách hàng."


@dataclass(frozen=True)
class Plan:
    name: str
    price_vnd: int | None  # mỗi tháng; None = liên hệ
    summary: str
    features: tuple[str, ...]
    daily_site_tools: int | None  # None = không giới hạn
    max_projects: int | None = None  # None = không giới hạn


PLANS = {
    "free": Plan(
        "Miễn phí", 0, "Xem bản đồ, hồ sơ địa bàn và thử công cụ chọn vị trí.", (SITE_TOOLS, PROJECTS), 5, 1
    ),
    "pro": Plan("Pro", 149_000, "Dành cho người đang chọn mặt bằng.", tuple(FEATURES), None),
    "business": Plan(
        "Doanh nghiệp", None, "Như Pro, thêm hỗ trợ riêng cho chuỗi cửa hàng.", tuple(FEATURES), None
    ),
}


def bearer(authorization: Annotated[str | None, Header(include_in_schema=False)] = None) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


Token = Annotated[str, Depends(bearer)]


def current_plan(user_id: int) -> tuple[str, Any]:
    row = repo.active_subscription(user_id)
    return (row["plan"], row["ends_at"]) if row else ("free", None)


def access(token: str) -> dict[str, Any]:
    enforced = get_settings().plans_enforced
    user = accounts.user_of(token)
    plan_id, ends_at = current_plan(user["id"]) if user else ("free", None)
    plan = PLANS[plan_id]
    features = plan.features if user else ()
    limit = plan.daily_site_tools
    if not enforced:
        features, limit = tuple(FEATURES), None
    return {
        "enforced": enforced,
        "user": user,
        "plan": plan_id,
        "plan_name": plan.name,
        "ends_at": ends_at,
        "features": list(features),
        "site_tools": {"used": repo.used_today(user["id"], SITE_TOOLS) if user else 0, "limit": limit},
        "periods": [
            {**row, "plan_name": PLANS[row["plan"]].name}
            for row in (repo.subscriptions(user["id"]) if user else [])
        ],
    }


def denied(status: int, code: str, feature: str, message: str) -> HTTPException:
    return HTTPException(status, {"code": code, "feature": feature, "message": message})


def signed_in(token: str, feature: str, message: str) -> Row:
    """Người đang đăng nhập, dùng cho dữ liệu riêng của tài khoản (kể cả khi không bật giới hạn gói)."""
    user = accounts.user_of(token)
    if not user:
        raise denied(401, "login_required", feature, message)
    return user


def authorize(token: str, feature: str) -> tuple[int, Plan] | None:
    """(mã người dùng, gói) nếu được dùng; None khi máy chủ không bật giới hạn gói."""
    if not get_settings().plans_enforced:
        return None
    name = FEATURES[feature]
    user = accounts.user_of(token)
    if not user:
        raise denied(401, "login_required", feature, f"{name}: cần đăng nhập để dùng.")
    plan = PLANS[current_plan(user["id"])[0]]
    if feature not in plan.features:
        raise denied(403, "upgrade_required", feature, f"{name}: có trong gói Pro.")
    return user["id"], plan


def require(feature: str) -> Callable[[str], None]:
    """Dependency chặn endpoint khi gói hiện tại không có tính năng."""

    def check(token: Token) -> None:
        authorize(token, feature)

    return check


@contextmanager
def site_tool_use(token: str) -> Iterator[None]:
    """Trừ một lượt trong ngày; phép tính lỗi thì trả lại lượt."""
    allowed = authorize(token, SITE_TOOLS)
    if allowed is None or allowed[1].daily_site_tools is None:
        yield
        return
    user_id, plan = allowed
    limit = plan.daily_site_tools
    assert limit is not None
    if not repo.take_use(user_id, SITE_TOOLS, limit):
        raise denied(
            403,
            "quota_exceeded",
            SITE_TOOLS,
            f"Đã dùng hết {limit} lượt hôm nay của gói {plan.name}. Gói Pro không giới hạn lượt.",
        )
    try:
        yield
    except BaseException:
        repo.return_use(user_id, SITE_TOOLS)
        raise
