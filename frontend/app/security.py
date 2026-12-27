"""Tiêu đề bảo mật cho mọi phản hồi. Trang gọi thêm máy chủ ngoài nào thì phải khai ở csp()."""

import secrets

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    # Vẫn gửi tên miền: WeMap dựa vào đó để giới hạn token
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), payment=()",
}


# WeMap cho địa chỉ biểu tượng của kiểu Bright và ảnh nền của kiểu Liberty nằm ở hai trang GitHub này
MAP = "https://*.wemap.asia https://openmaptiles.github.io https://klokantech.github.io"


def csp(nonce: str = "") -> str:
    inline = f" 'nonce-{nonce}'" if nonce else ""
    return "; ".join(
        [
            "default-src 'self'",
            f"script-src 'self' https://unpkg.com{inline}",
            # WeMap và HTMX tự chèn style vào trang
            "style-src 'self' 'unsafe-inline' https://unpkg.com https://fonts.googleapis.com",
            "font-src 'self' data: https://fonts.gstatic.com",
            f"img-src 'self' data: blob: {MAP}",
            f"connect-src 'self' data: blob: {MAP}",
            "worker-src 'self' blob:",
            # Đặt đơn là biểu mẫu chuyển hướng sang VNPay, trình duyệt kiểm tra cả địa chỉ chuyển tới
            "form-action 'self' https://sandbox.vnpayment.vn",
            "frame-ancestors 'self'",
            "base-uri 'self'",
            "object-src 'none'",
        ]
    )


def secure(headers: MutableHeaders, nonce: str = "") -> None:
    """Trang tự đặt chính sách riêng (bản đồ ngoại tuyến) thì giữ nguyên."""
    for name, value in HEADERS.items():
        headers.setdefault(name, value)
    if headers.get("content-type", "").startswith("text/html"):
        headers.setdefault("Content-Security-Policy", csp(nonce))


class SecurityHeaders:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        nonce = secrets.token_urlsafe(16)
        scope.setdefault("state", {})["csp_nonce"] = nonce

        async def send_secure(message: Message) -> None:
            if message["type"] == "http.response.start":
                secure(MutableHeaders(scope=message), nonce)
            await send(message)

        await self.app(scope, receive, send_secure)
