"""Chạy kịch bản trên trình duyệt thật (Playwright). Không dùng token WeMap, nên kiểm tra
các bảng HTMX và map.js ở chế độ chưa có bản đồ. Cần mạng để tải HTMX từ CDN.

Cần backend đang chạy với dữ liệu mẫu (xem tests/conftest.py):
  uv run playwright install chromium
  TEST_BACKEND_URL=http://127.0.0.1:8001 uv run pytest -m e2e
"""

import socket
import threading
import time
from collections.abc import Iterator

import pytest
import uvicorn
from playwright.sync_api import Page, expect

pytestmark = [pytest.mark.e2e, pytest.mark.backend]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def live_server(backend_url: str) -> Iterator[str]:
    from app.api_client import close_api
    from app.config import get_settings
    from app.main import app

    get_settings.cache_clear()
    close_api()
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    t.join(timeout=5)


def test_search_then_open_profile(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.fill("#search", "binh")
    page.click('#search-results [data-select-area="TEST-B"]')
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Bình")
    expect(page.locator("#profile")).to_contain_text("chưa có dữ liệu")
    expect(page.locator("#search")).to_have_value("")


def test_ranking_updates_when_weight_changes(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.click('label[for="tab-rank"]')
    expect(page.locator("#rank-results .rank-list > li")).to_have_count(2)
    page.locator('input[name="competition"]').fill("0")
    expect(page.locator("#rank-results .weights-now")).to_contain_text("Cạnh tranh (trừ điểm) 0")
    page.click('button[type="reset"]')
    expect(page.locator("#rank-results .weights-now")).to_contain_text("Cạnh tranh (trừ điểm) 20")


def test_compare_two_areas(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.click('label[for="tab-rank"]')
    expect(page.locator("#rank-results .rank-list > li")).to_have_count(2)
    page.check('input[name="pin"][value="TEST-A"]')
    expect(page.locator("#rank-results")).to_contain_text("Chọn thêm ít nhất một khu vực")
    page.check('input[name="pin"][value="TEST-B"]')
    expect(page.locator("#rank-results .compare")).to_contain_text("So sánh 2 khu vực")


def test_click_rank_name_opens_profile(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.click('label[for="tab-rank"]')
    page.click('#rank-results [data-select-area="TEST-A"]')
    expect(page.locator("#tab-profile")).to_be_checked()
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Á")
