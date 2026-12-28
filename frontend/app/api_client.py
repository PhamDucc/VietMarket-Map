"""Gọi JSON API của backend qua HTTP. Mọi số liệu frontend hiển thị đều lấy từ đây."""

import copy
import logging
from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)


class BackendError(Exception):
    """Backend không trả lời được (tắt, lỗi mạng, lỗi 5xx)."""


class AccessDenied(Exception):
    """Cần đăng nhập, nâng cấp gói hoặc đã hết lượt trong ngày."""

    def __init__(self, detail: dict[str, Any]):
        super().__init__(detail["message"])
        self.detail = detail


def _denial(r: httpx.Response) -> dict[str, Any] | None:
    if r.status_code not in (401, 403):
        return None
    try:
        detail = r.json().get("detail")
    except (ValueError, AttributeError):
        return None
    return detail if isinstance(detail, dict) and {"code", "feature", "message"} <= detail.keys() else None


class BackendClient:
    _token = ""

    def __init__(
        self,
        base_url: str,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
        internal_key: str = "",
    ):
        self._http = httpx.Client(
            base_url=base_url.rstrip("/") + "/api/v1",
            timeout=timeout,
            transport=transport,
            headers={"X-Internal-Key": internal_key} if internal_key else {},
        )

    def for_token(self, token: str) -> "BackendClient":
        """Bản dùng chung kết nối, gắn phiên của một người dùng."""
        other = copy.copy(self)
        other._token = token
        return other

    def _headers(self) -> dict[str, str]:
        # Cookie do người dùng gửi: ký tự lạ thì coi như chưa đăng nhập
        ok = self._token.isascii() and self._token.isprintable()
        return {"Authorization": f"Bearer {self._token}"} if self._token and ok else {}

    def close(self) -> None:
        self._http.close()

    def _send(self, method: str, path: str, **kw: Any) -> httpx.Response:
        try:
            r = self._http.request(method, path, headers={**self._headers(), **kw.pop("headers", {})}, **kw)
        except httpx.HTTPError as e:
            raise BackendError(f"Không kết nối được backend: {e}") from e
        if r.headers.get("X-Rejected") == "internal-key":
            log.error("Backend từ chối khóa nội bộ: INTERNAL_API_KEY ở hai ứng dụng phải giống nhau")
            raise BackendError("Trang chưa kết nối được với máy chủ dữ liệu.")
        if r.status_code >= 500:
            raise BackendError(f"Backend lỗi {r.status_code} khi gọi {path}")
        if denied := _denial(r):
            raise AccessDenied(denied)
        return r

    def _json(self, method: str, path: str, **kw: Any) -> Any:
        r = self._send(method, path, **kw)
        r.raise_for_status()
        return r.json()

    # --- các endpoint frontend dùng ---
    def access(self) -> dict[str, Any]:
        return dict(self._json("GET", "/account/access"))

    def plans(self) -> dict[str, Any]:
        return dict(self._json("GET", "/plans"))

    def open_session(
        self, action: str, payload: dict[str, Any], client_ip: str
    ) -> tuple[dict[str, Any] | None, str]:
        """action: "login" | "register". Trả (phiên, "") hoặc (None, lý do để hiện cho người dùng)."""
        r = self._send("POST", f"/account/{action}", json=payload, headers={"X-Client-IP": client_ip})
        if r.is_success:
            return dict(r.json()), ""
        if r.status_code == 422:
            return None, "Email không hợp lệ hoặc mật khẩu không đủ 8 ký tự."
        return None, str(r.json().get("detail", "Không thực hiện được. Thử lại sau."))

    def account_action(self, action: str, payload: dict[str, str]) -> str:
        """action: "password" | "delete". Trả lý do không làm được, chuỗi rỗng khi thành công."""
        r = self._send("POST", f"/account/{action}", json=payload)
        if r.is_success:
            return ""
        if r.status_code == 422:
            return "Nhập đủ mật khẩu; mật khẩu mới cần 8–128 ký tự."
        return str(r.json().get("detail", "Không thực hiện được. Thử lại sau."))

    def close_session(self) -> None:
        self._send("POST", "/account/logout")

    def create_payment(self, plan: str, client_ip: str) -> tuple[dict[str, Any] | None, str]:
        r = self._send("POST", "/payments", json={"plan": plan}, headers={"X-Client-IP": client_ip})
        if r.is_success:
            return dict(r.json()), ""
        if r.status_code == 422:
            return None, "Gói này chưa mở thanh toán."
        return None, str(r.json().get("detail", "Không tạo được đơn. Thử lại sau."))

    def payments(self) -> list[dict[str, Any]]:
        return list(self._json("GET", "/payments"))

    def payment(self, ref: str, check: bool = False) -> tuple[dict[str, Any] | None, str]:
        """Một đơn của người đang đăng nhập; check: nhờ backend hỏi lại VNPay trước."""
        path, error = f"/payments/{quote(ref, safe='')}", ""
        if check:
            r = self._send("POST", path + "/check")
            if r.status_code == 429:
                error = str(r.json()["detail"])
        r = self._send("GET", path)
        if r.status_code == 404:
            return None, "Không tìm thấy đơn này."
        r.raise_for_status()
        return dict(r.json()), error

    def payment_ipn(self, query: str) -> dict[str, Any]:
        r = self._send("POST", "/payments/vnpay/ipn", json={"query": query})
        if not r.is_success:  # chuỗi quá dài: không phải yêu cầu của VNPay
            return {"RspCode": "97", "Message": "Invalid signature"}
        return dict(r.json())

    def payment_return(self, query: str) -> str:
        """Mã đơn, hoặc chuỗi rỗng khi không xác minh được."""
        r = self._send("POST", "/payments/vnpay/return", json={"query": query})
        return str(r.json()["ref"]) if r.is_success else ""

    def projects(self) -> dict[str, Any]:
        return dict(self._json("GET", "/projects"))

    def project(self, project_id: str) -> dict[str, Any] | None:
        r = self._send("GET", f"/projects/{project_id}")
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return dict(r.json())

    def save_project(
        self, name: str, content: dict[str, Any] | None, project_id: str = ""
    ) -> tuple[dict[str, Any] | None, str]:
        """Tạo mới, hoặc cập nhật khi có project_id; content None là chỉ đổi tên."""
        body = {"name": name, "content": content} if content is not None else {"name": name}
        if project_id:
            r = self._send("PATCH", f"/projects/{project_id}", json=body)
        else:
            r = self._send("POST", "/projects", json=body)
        if r.is_success:
            return dict(r.json()), ""
        if r.status_code == 422:
            return None, "Tên dự án cần 1–80 ký tự; lựa chọn trên bản đồ phải hợp lệ."
        return None, str(r.json().get("detail", "Không lưu được. Thử lại sau."))

    def report_frame(self, project_id: str) -> dict[str, Any] | None:
        r = self._send("GET", f"/projects/{project_id}/report/frame")
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return dict(r.json())

    def report_with_map(self, project_id: str, saved: str, image: bytes) -> httpx.Response:
        return self._send(
            "POST",
            f"/projects/{project_id}/report.pdf",
            params={"saved": saved},
            content=image,
            headers={"Content-Type": "image/jpeg"},
        )

    def delete_project(self, project_id: str) -> bool:
        return self._send("DELETE", f"/projects/{project_id}").is_success

    def meta(self) -> dict[str, Any]:
        return dict(self._json("GET", "/meta"))

    def search_places(self, q: str, limit: int = 8) -> dict[str, Any]:
        return dict(
            self._json(
                "GET", "/search/places", params={"q": q, "limit": limit, "kind": "all", "extended": "true"}
            )
        )

    def profile(self, geo_code: str) -> dict[str, Any] | None:
        r = self._send("GET", f"/regions/{geo_code}/profile")
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return dict(r.json())

    def demand(self, geo_code: str) -> dict[str, Any] | None:
        """Nhu cầu, mong muốn và nhận định của một phường. None nếu máy chủ chưa có dữ liệu cà phê."""
        try:
            r = self._send("GET", f"/coffee/{geo_code}")
        except BackendError:
            return None
        return dict(r.json()) if r.is_success else None

    def start(self, group: str, budget: int, ward: str) -> dict[str, Any] | None:
        """Bước Chọn. None nếu backend từ chối lựa chọn."""
        r = self._send("GET", "/coffee/start", params={"group": group, "budget": budget, "ward": ward})
        if r.status_code == 422:
            return None
        r.raise_for_status()
        return dict(r.json())

    def rank(self, weights: dict[str, float]) -> dict[str, Any]:
        return dict(self._json("POST", "/scoring/rank", json={"weights": weights}))

    def survey_count(self, polygon: Any) -> dict[str, Any] | None:
        """None nếu backend từ chối vùng vẽ (422: không phải đa giác hợp lệ)."""
        r = self._send("POST", "/survey/count", json={"polygon": polygon})
        if r.status_code == 422:
            return None
        r.raise_for_status()
        return dict(r.json())

    def analyze(self, path: str, payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        """Gọi một dịch vụ phân tích vị trí. Trả (kết quả, "") hoặc (None, lý do để hiện cho người dùng)."""
        r = self.proxy_post(path, payload)
        if r.is_success:
            return dict(r.json()), ""
        if denied := _denial(r):
            raise AccessDenied(denied)
        try:
            detail = r.json().get("detail")
        except (ValueError, AttributeError):
            detail = None
        if isinstance(detail, dict):  # /wemap/directions gói thông báo trong detail.message
            detail = detail.get("message")
        return None, detail if isinstance(detail, str) else f"Không phân tích được (mã {r.status_code})."

    def proxy_post(self, path: str, payload: dict[str, Any]) -> httpx.Response:
        try:
            return self._http.post("/" + path, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            raise BackendError("Backend không phản hồi.") from exc

    def proxy_get(self, path: str, params: list[tuple[str, str]]) -> httpx.Response:
        """Chuyển tiếp nguyên văn một GET (dùng cho map.js lấy GeoJSON)."""
        try:
            return self._http.get("/" + path, params=tuple(params), headers=self._headers())
        except httpx.HTTPError as exc:
            raise BackendError("Backend không phản hồi.") from exc


_client: BackendClient | None = None


def get_api() -> Iterator[BackendClient]:
    """Dependency FastAPI; test thay bằng app.dependency_overrides[get_api]."""
    global _client
    if _client is None:
        s = get_settings()
        key = s.internal_api_key.get_secret_value() if s.internal_api_key else ""
        _client = BackendClient(s.backend_url, s.backend_timeout, internal_key=key)
    yield _client


def close_api() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
