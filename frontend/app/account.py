"""Đăng ký, đăng nhập, tài khoản, bảng giá. Mật khẩu và quyền do backend xử lý; ở đây chỉ giữ cookie phiên."""

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any
from urllib.parse import urlencode, urlsplit

import httpx
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app import ui
from app.api_client import BackendClient, BackendError, get_api
from app.config import get_settings

COOKIE = "vmm_session"
PRIVATE = {"Cache-Control": "private, no-store"}
VIETNAM = timezone(timedelta(hours=7))
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


class SameOriginOnly:
    """Chống CSRF: từ chối yêu cầu ghi do trang khác gửi tới, dựa vào header trình duyệt tự đặt.

    Yêu cầu không có cả Sec-Fetch-Site lẫn Origin không phải từ biểu mẫu trình duyệt nên được đi qua.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in UNSAFE:
            head = {k.decode("latin-1"): v.decode("latin-1") for k, v in scope["headers"]}
            site, origin = head.get("sec-fetch-site"), head.get("origin")
            foreign = (
                site not in ("same-origin", "none")
                if site
                else origin is not None and urlsplit(origin).netloc != head.get("host")
            )
            if foreign:
                await JSONResponse({"detail": "Yêu cầu đến từ trang khác."}, 403)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def get_session_api(request: Request, base: Annotated[BackendClient, Depends(get_api)]) -> BackendClient:
    """Client gắn phiên của người đang xem trang."""
    return base.for_token(request.cookies.get(COOKIE, ""))


Api = Annotated[BackendClient, Depends(get_session_api)]


def viewer_of(api: BackendClient) -> dict[str, Any] | None:
    """Quyền của người xem để vẽ giao diện. None khi không hỏi được: vẫn hiện trang, backend tự chặn."""
    try:
        return api.access()
    except (BackendError, httpx.HTTPStatusError):
        return None


def can(viewer: dict[str, Any] | None, feature: str) -> bool:
    return viewer is None or feature in viewer["features"]


def local_date(value: str | None) -> str:
    if not value:
        return ""
    return datetime.fromisoformat(value).astimezone(VIETNAM).strftime("%d/%m/%Y")


def local_datetime(value: str | None) -> str:
    if not value:
        return ""
    return datetime.fromisoformat(value).astimezone(VIETNAM).strftime("%H:%M %d/%m/%Y")


def safe_next(value: str) -> str:
    """Chỉ quay về đường dẫn trong trang này, không chuyển hướng ra ngoài."""
    ok = value.startswith("/") and not value.startswith(("//", "/\\")) and value.isprintable()
    return value if ok else "/account"


def client_ip(request: Request) -> str:
    s = get_settings()
    header = s.client_ip_header or (
        "x-real-ip" if s.vercel else ""
    )  # Vercel ghi đè header này, không giả được
    value = request.headers.get(header, "").split(",")[0].strip() if header else ""
    return (value or (request.client.host if request.client else "unknown"))[:64]


def _secure(request: Request) -> bool:
    return "https" in (request.url.scheme, request.headers.get("x-forwarded-proto", "").split(",")[0].strip())


router = APIRouter(include_in_schema=False)


def page(request: Request, name: str, ctx: dict[str, Any], status: int = 200) -> Response:
    from app.routes import templates

    return templates.TemplateResponse(request, name, ctx, status_code=status, headers=PRIVATE)


def _form(request: Request, mode: str, next_url: str, **ctx: Any) -> Response:
    query = "?" + urlencode({"next": next_url}) if next_url != "/account" else ""
    ctx = {"mode": mode, "next": next_url, "query": query, "viewer": None, "email": "", "error": "", **ctx}
    return page(request, "account_form.html", ctx, 400 if ctx["error"] else 200)


def _start_session(request: Request, session: dict[str, Any], next_url: str) -> Response:
    r = RedirectResponse(next_url, 303, headers=PRIVATE)
    r.set_cookie(
        COOKIE,
        session["token"],
        expires=datetime.fromisoformat(session["expires_at"]),
        httponly=True,
        secure=_secure(request),
        samesite="lax",
    )
    return r


@router.get("/login", response_class=HTMLResponse)
def loginpage(request: Request, next: str = "/account") -> Response:
    return _form(request, "login", safe_next(next))


@router.get("/register", response_class=HTMLResponse)
def registerpage(request: Request, next: str = "/account") -> Response:
    return _form(request, "register", safe_next(next))


@router.post("/login", response_class=HTMLResponse)
def login(
    request: Request,
    api: Api,
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    next: Annotated[str, Form()] = "/account",
) -> Response:
    session, error = api.open_session("login", {"email": email, "password": password}, client_ip(request))
    if not session:
        return _form(request, "login", safe_next(next), email=email, error=error)
    return _start_session(request, session, safe_next(next))


@router.post("/register", response_class=HTMLResponse)
def register(
    request: Request,
    api: Api,
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    terms: Annotated[bool, Form()] = False,
    consent: Annotated[bool, Form()] = False,
    next: Annotated[str, Form()] = "/account",
) -> Response:
    if not (terms and consent):
        error = "Cần đồng ý với điều khoản và việc lưu dữ liệu tài khoản để đăng ký."
        return _form(request, "register", safe_next(next), email=email, error=error)
    body = {"email": email, "password": password, "terms": True, "consent": True}
    session, error = api.open_session(
        "register", body | {"policy_version": ui.POLICY_VERSION}, client_ip(request)
    )
    if not session:
        return _form(request, "register", safe_next(next), email=email, error=error)
    return _start_session(request, session, safe_next(next))


@router.post("/logout")
def logout(api: Api) -> Response:
    api.close_session()
    r = RedirectResponse("/", 303, headers=PRIVATE)
    r.delete_cookie(COOKIE, httponly=True, samesite="lax")
    return r


@router.get("/account", response_class=HTMLResponse)
def account(request: Request, api: Api, done: str = "") -> Response:
    return _account(request, api, notice="Đã đổi mật khẩu." if done == "password" else "")


def _account(request: Request, api: BackendClient, failed: str = "", error: str = "", **ctx: Any) -> Response:
    viewer = api.access()
    if not viewer["user"]:
        return RedirectResponse("/login", 303, headers=PRIVATE)
    ctx |= {"viewer": viewer, "orders": api.payments(), "failed": failed, "error": error}
    return page(request, "account.html", ctx, 400 if error else 200)


@router.post("/account/password", response_class=HTMLResponse)
def change_password(
    request: Request,
    api: Api,
    password: Annotated[str, Form()] = "",
    new_password: Annotated[str, Form()] = "",
) -> Response:
    error = api.account_action("password", {"password": password, "new_password": new_password})
    if error:
        return _account(request, api, "password", error)
    return RedirectResponse("/account?done=password", 303, headers=PRIVATE)


@router.post("/account/delete", response_class=HTMLResponse)
def delete_account(request: Request, api: Api, password: Annotated[str, Form()] = "") -> Response:
    error = api.account_action("delete", {"password": password})
    if error:
        return _account(request, api, "delete", error)
    r = page(request, "account_deleted.html", {"viewer": None})
    r.delete_cookie(COOKIE, httponly=True, samesite="lax")
    return r


def pricing_page(request: Request, api: BackendClient, feature: str = "", error: str = "") -> Response:
    table = api.plans()
    wanted = next((f["name"] for f in table["features"] if f["id"] == feature), "")
    ctx = {"table": table, "wanted": wanted, "error": error, "viewer": viewer_of(api)}
    return page(request, "pricing.html", ctx, 400 if error else 200)


@router.get("/pricing", response_class=HTMLResponse)
def pricing(request: Request, api: Api, feature: str = "") -> Response:
    return pricing_page(request, api, feature)
