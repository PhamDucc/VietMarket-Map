"""Cookie phiên, chống CSRF, chuyển hướng và lời mời nâng cấp, với backend giả."""

import json

import httpx
import pytest

from app import ui
from tests.unit.test_routes import _client, fake_backend

USER = {"email": "an@example.test", "created_at": "2026-12-27T01:00:00+00:00"}
FREE = {
    "enforced": True,
    "user": USER,
    "plan": "free",
    "plan_name": "Miễn phí",
    "ends_at": None,
    "features": ["site_tools"],
    "site_tools": {"used": 2, "limit": 5},
    "periods": [],
}
ANON = {**FREE, "user": None, "features": []}


def denied(status: int, code: str, feature: str) -> httpx.Response:
    detail = {"code": code, "feature": feature, "message": f"Bị chặn {feature}"}
    return httpx.Response(status, json={"detail": detail})


def backend(request: httpx.Request) -> httpx.Response:
    path = request.url.path.removeprefix("/api/v1")
    signed_in = request.headers.get("authorization") == "Bearer ma-phien"
    if path == "/account/access":
        return httpx.Response(200, json=FREE if signed_in else ANON)
    if path in ("/account/login", "/account/register"):
        assert request.headers["x-client-ip"]
        body = json.loads(request.content)
        if path == "/account/register":
            assert body["terms"] and body["consent"] and body["policy_version"] == ui.POLICY_VERSION
        if body["password"] == "sai":
            return httpx.Response(401, json={"detail": "Email hoặc mật khẩu không đúng."})
        return httpx.Response(200, json={"token": "ma-phien", "expires_at": "2099-01-01T00:00:00+00:00"})
    if path in ("/account/password", "/account/delete"):
        if json.loads(request.content)["password"] == "sai":
            return httpx.Response(400, json={"detail": "Mật khẩu hiện tại không đúng."})
        return httpx.Response(204)
    if path == "/payments":
        return httpx.Response(200, json=[])
    if path == "/account/logout":
        return httpx.Response(204)
    if path == "/scoring/rank" and json.loads(request.content)["weights"].get("competition") == 0:
        return denied(403, "upgrade_required", "custom_weights")
    if path == "/market/recommendations":
        return denied(401, "login_required", "site_tools")
    if path in ("/coffee/report.pdf", "/studio/report"):
        return denied(403, "upgrade_required", "export")
    return fake_backend(request)


@pytest.fixture
def client():
    yield from _client(backend)


def sign_in(client, **extra):
    data = {"email": "an@example.test", "password": "mat-khau-dung", **extra}
    return client.post("/login", data=data, follow_redirects=False)


def test_login_sets_protected_cookie_and_logout_clears_it(client):
    r = sign_in(client, next="/studio")
    cookie = r.headers["set-cookie"]
    assert r.status_code == 303 and r.headers["location"] == "/studio"
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Secure" not in cookie
    assert (
        "Secure"
        in client.post(
            "/login",
            data={"email": "a", "password": "b"},
            headers={"x-forwarded-proto": "https"},
            follow_redirects=False,
        ).headers["set-cookie"]
    )
    sign_in(client)
    page = client.get("/account").text
    assert "an@example.test" in page and "2/5 lượt" in page and "27/12/2026" in page
    assert 'vmm_session=""' in client.post("/logout", follow_redirects=False).headers["set-cookie"]


@pytest.mark.parametrize("target", ["https://xau.test", "//xau.test", "/\\xau.test", "javascript:1"])
def test_login_never_redirects_outside(client, target):
    assert sign_in(client, next=target).headers["location"] == "/account"


def test_wrong_password_keeps_email_not_password(client):
    r = sign_in(client, password="sai")
    assert r.status_code == 400 and "không đúng" in r.text
    assert 'value="an@example.test"' in r.text and 'value="sai"' not in r.text
    assert "set-cookie" not in r.headers


def test_register_requires_consent(client):
    body = {"email": "an@example.test", "password": "mat-khau-dung"}
    for ticked in ({}, {"consent": "true"}, {"terms": "true"}):
        r = client.post("/register", data=body | ticked)
        assert r.status_code == 400 and "Cần đồng ý" in r.text
    form = client.get("/register").text
    assert "checked" not in form and 'href="/terms"' in form and 'href="/privacy"' in form
    r = client.post("/register", data=body | {"terms": "true", "consent": "true"}, follow_redirects=False)
    assert r.status_code == 303


@pytest.mark.parametrize(
    "headers",
    [
        {"sec-fetch-site": "cross-site"},
        {"sec-fetch-site": "same-site"},
        {"origin": "https://xau.test"},
        {"origin": "null"},
    ],
)
def test_foreign_writes_are_rejected(client, headers):
    for path in ("/login", "/logout", "/ui/ranking", "/api/v1/studio/report"):
        assert client.post(path, headers=headers).status_code == 403
    ok = {"origin": "http://testserver", "sec-fetch-site": "same-origin"}
    assert client.post("/logout", headers=ok, follow_redirects=False).status_code == 303


def test_account_page_needs_login(client):
    r = client.get("/account", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_ranking_falls_back_with_invitation(client):
    html = client.post("/ui/ranking", data={"competition": 0}).text
    assert 'data-denied="upgrade_required"' in html and "Khu X" in html


def test_site_tool_invites_to_sign_in(client):
    r = client.post("/ui/recommendations", data={"ward": "00166"})
    assert r.status_code == 200 and "/register" in r.text


def test_downloads_explain_instead_of_showing_json(client):
    link = client.get("/api/v1/coffee/report.pdf", headers={"accept": "text/html"}, follow_redirects=False)
    assert link.status_code == 303 and link.headers["location"] == "/pricing?feature=export"
    r = client.post("/api/v1/studio/report", json={"format": "pdf"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "upgrade_required"


def test_account_api_is_not_proxied(client):
    assert client.get("/api/v1/account/access").status_code == 404
    assert client.post("/api/v1/account/login", json={}).status_code == 404


def test_sliders_are_locked_only_without_the_feature(client):
    assert "gói Pro" in client.get("/").text
    page = client.get("/studio")
    assert "Xuất báo cáo có trong" in page.text and page.headers["cache-control"] == "private, no-store"


def test_password_change_and_account_deletion(client):
    sign_in(client)
    r = client.post("/account/password", data={"password": "sai", "new_password": "mat-khau-moi"})
    assert r.status_code == 400 and "không đúng" in r.text and "<details open>" in r.text
    r = client.post("/account/password", data={"password": "dung", "new_password": "mat-khau-moi"})
    assert r.status_code == 200 and "Đã đổi mật khẩu" in r.text
    r = client.post("/account/delete", data={"password": "sai"})
    assert r.status_code == 400 and "set-cookie" not in r.headers
    assert client.post("/account/delete", headers={"sec-fetch-site": "cross-site"}).status_code == 403
    r = client.post("/account/delete", data={"password": "dung"})
    assert "Đã xóa tài khoản" in r.text and 'vmm_session=""' in r.headers["set-cookie"]
