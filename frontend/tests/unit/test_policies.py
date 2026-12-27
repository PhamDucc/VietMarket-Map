"""Ba trang chính sách và chân trang."""

import re

import httpx
import pytest

from app.config import get_settings
from tests.unit.test_payment import backend
from tests.unit.test_routes import _client

PATHS = ["/terms", "/privacy", "/refund"]


@pytest.fixture
def client():
    yield from _client(backend)


@pytest.fixture
def offline():
    yield from _client(lambda request: httpx.Response(500))


def test_every_page_links_to_all_policies(client):
    for path in ["/", "/studio", "/pricing", "/login", "/register", *PATHS]:
        text = client.get(path).text
        footer = re.search(r'<footer class="site-footer">.*?</footer>', text, re.S)
        assert footer and re.findall(r'href="(/\w+)"', footer[0]) == PATHS, path
        assert text.count('class="site-footer"') == 1, path


def test_policy_content(client):
    assert "không dự báo doanh thu" in client.get("/terms").text.lower()
    privacy = client.get("/privacy").text
    for text in (
        "argon2",
        "14 ngày",
        "địa chỉ IP",
        "Xóa tài khoản",
        "WeMap",
        "VNPay",
        "Vercel",
        "Neon",
        "Singapore",
    ):
        assert text in privacy
    refund = client.get("/refund").text
    for text in ("149.000 đ cho 30 ngày", "thử nghiệm", "không tự gia hạn"):
        assert text in refund
    assert "28/12/2026" in refund


@pytest.mark.parametrize("path", PATHS)
def test_policies_open_when_backend_is_down(offline, path):
    assert offline.get(path).status_code == 200


def test_contact_email_comes_from_settings(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "contact_email", "")
    assert "mailto:" not in client.get("/terms").text
    monkeypatch.setattr(get_settings(), "contact_email", "nhom@example.test")
    assert 'href="mailto:nhom@example.test"' in client.get("/terms").text
