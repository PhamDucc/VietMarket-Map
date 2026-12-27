"""Chỉ nhận yêu cầu từ frontend khi backend có địa chỉ công khai (Vercel)."""

import hmac

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

HEADER = "x-internal-key"


class InternalKeyOnly:
    """Đặt key: yêu cầu phải mang đúng khóa. Không có key mà vẫn gắn lớp này: từ chối tất cả."""

    def __init__(self, app: ASGIApp, key: str) -> None:
        self.app = app
        self.key = key.encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            if not self.key:
                await JSONResponse({"detail": "Máy chủ chưa đặt khóa nội bộ."}, 503)(scope, receive, send)
                return
            sent = next((v for k, v in scope["headers"] if k == HEADER.encode()), b"")
            if not hmac.compare_digest(sent, self.key):
                reply = JSONResponse(
                    {"detail": "Chỉ nhận yêu cầu từ trang web."}, 403, {"X-Rejected": "internal-key"}
                )
                await reply(scope, receive, send)
                return
        await self.app(scope, receive, send)
