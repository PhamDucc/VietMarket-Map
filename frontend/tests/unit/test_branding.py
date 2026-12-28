"""Logo, biểu tượng trang và thẻ chia sẻ đều trỏ tới tệp có thật."""

import json
import re

import httpx
import pytest

from app import ui
from tests.unit.test_routes import _client


@pytest.fixture
def client():
    yield from _client(lambda request: httpx.Response(401, json={"detail": "chưa đăng nhập"}))


def test_icons_and_share_image_exist(client):
    page = client.get("/terms", headers={"x-forwarded-proto": "https"}).text
    head = page.split("</head>")[0]
    links = re.findall(r'(?:href|content)="(?:https?://testserver)?(/static/(?:img/|manifest)[^"]+)"', head)
    assert len(links) == 5
    assert 'property="og:image" content="https://testserver/static/img/share.png' in head
    assert 'property="og:title" content="Điều khoản sử dụng · VietMarket Map"' in head
    assert re.search(r'class="brand" href="/"><img src="/static/img/logo\.svg[^>]+alt=""', page)
    icons = [i["src"] for i in json.loads((ui.STATIC_DIR / "manifest.json").read_text("utf-8"))["icons"]]
    for url in (*links, *icons):
        assert client.get(url).status_code == 200, url


def test_browser_default_favicon(client):
    r = client.get("/favicon.ico")
    assert r.status_code == 200 and r.content[:4] == b"\0\0\1\0"
