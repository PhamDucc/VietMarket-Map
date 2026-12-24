"""Gọi JSON API của backend qua HTTP. Mọi số liệu frontend hiển thị đều lấy từ đây."""

from collections.abc import Iterator
from typing import Any

import httpx

from app.config import get_settings


class BackendError(Exception):
    """Backend không trả lời được (tắt, lỗi mạng, lỗi 5xx)."""


class BackendClient:
    def __init__(self, base_url: str, timeout: float = 30.0, transport: httpx.BaseTransport | None = None):
        self._http = httpx.Client(
            base_url=base_url.rstrip("/") + "/api/v1", timeout=timeout, transport=transport
        )

    def close(self) -> None:
        self._http.close()

    def _send(self, method: str, path: str, **kw: Any) -> httpx.Response:
        try:
            r = self._http.request(method, path, **kw)
        except httpx.HTTPError as e:
            raise BackendError(f"Không kết nối được backend: {e}") from e
        if r.status_code >= 500:
            raise BackendError(f"Backend lỗi {r.status_code} khi gọi {path}")
        return r

    def _json(self, method: str, path: str, **kw: Any) -> Any:
        r = self._send(method, path, **kw)
        r.raise_for_status()
        return r.json()

    # --- các endpoint frontend dùng ---
    def meta(self) -> dict[str, Any]:
        return dict(self._json("GET", "/meta"))

    def search_places(self, q: str, limit: int = 8) -> dict[str, Any]:
        return dict(self._json("GET", "/search/places", params={"q": q, "limit": limit}))

    def profile(self, geo_code: str) -> dict[str, Any] | None:
        r = self._send("GET", f"/regions/{geo_code}/profile")
        if r.status_code == 404:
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
        try:
            detail = r.json().get("detail")
        except (ValueError, AttributeError):
            detail = None
        if isinstance(detail, dict):  # /wemap/directions gói thông báo trong detail.message
            detail = detail.get("message")
        return None, detail if isinstance(detail, str) else f"Không phân tích được (mã {r.status_code})."

    def proxy_post(self, path: str, payload: dict[str, Any]) -> httpx.Response:
        try:
            return self._http.post("/" + path, json=payload)
        except httpx.HTTPError as exc:
            raise BackendError("Backend không phản hồi.") from exc

    def proxy_get(self, path: str, params: list[tuple[str, str]]) -> httpx.Response:
        """Chuyển tiếp nguyên văn một GET (dùng cho map.js lấy GeoJSON)."""
        try:
            return self._http.get("/" + path, params=tuple(params))
        except httpx.HTTPError as exc:
            raise BackendError("Backend không phản hồi.") from exc


_client: BackendClient | None = None


def get_api() -> Iterator[BackendClient]:
    """Dependency FastAPI; test thay bằng app.dependency_overrides[get_api]."""
    global _client
    if _client is None:
        s = get_settings()
        _client = BackendClient(s.backend_url, s.backend_timeout)
    yield _client


def close_api() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
