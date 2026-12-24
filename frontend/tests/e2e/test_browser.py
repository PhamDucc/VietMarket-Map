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
from playwright.sync_api import Page, Route, expect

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


def test_site_tab_keeps_open_and_reports_problems(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.click('label[for="tab-site"]')
    page.click("#site-recs-form button")
    expect(page.locator("#site-recs")).to_contain_text("Chọn một xã, phường")
    page.click("#site-zones-form button")
    expect(page.locator("#site-zones")).to_contain_text("Chọn vị trí cửa hàng")
    page.click("#site-route-form button")
    expect(page.locator("#site-route")).to_contain_text("Chọn cả cửa hàng (A) và điểm đi (B)")
    # Chọn địa bàn khi đang ở tab Vị trí: giữ tab, đổi xã/phường của form gợi ý
    page.fill("#search", "binh")
    page.click('#search-results [data-select-area="TEST-B"]')
    expect(page.locator("#site-ward-name")).to_have_text("Khu mẫu Bình")
    expect(page.locator("#tab-site")).to_be_checked()


def test_recommended_points_draw_zones_and_route(page: Page, live_server: str) -> None:
    """Danh sách gợi ý được giả lập; kiểm tra map.js đặt điểm A, B và vẽ kết quả HTMX lên bản đồ."""
    items = "".join(
        f'<div data-site data-rank="{i}" data-lng="{105.8 + i / 100}" data-lat="21.03">'
        '<button data-use="a">A</button><button data-use="b">B</button></div>'
        for i in (1, 2)
    )
    zone = (
        '{"type":"FeatureCollection","features":[{"type":"Feature","properties":{"minutes":5},'
        '"geometry":{"type":"Polygon","coordinates":[[[105.8,21],[105.82,21],[105.82,21.02],[105.8,21]]]}}]}'
    )
    sent: list[str] = []
    page.route("**/ui/recommendations", lambda r: r.fulfill(content_type="text/html", body=items))

    def zones(r: Route) -> None:
        sent.append(r.request.post_data or "")
        r.fulfill(content_type="text/html", body=f"<div data-geo='{zone}'>xong</div>")

    page.route("**/ui/isochrones", zones)
    page.goto(live_server)
    page.click('label[for="tab-site"]')
    page.click("#site-recs-form button")
    expect(page.locator("#local-sites path")).to_have_count(2)
    page.locator('[data-use="a"]').first.click()
    page.locator('[data-use="b"]').last.click()
    expect(page.locator("#local-sites path")).to_have_count(4)
    page.click("#site-zones-form button")
    expect(page.locator("#local-sites path")).to_have_count(5)
    assert "lng=105.81" in sent[0] and "direction=inbound" in sent[0]
    # Chú giải có thêm vùng phục vụ; đổi phương tiện thì kết quả cũ bị ghi là cũ
    expect(page.locator("#legend")).to_contain_text("Vùng phục vụ 5 phút")
    expect(page.locator("#site-zones[data-stale]")).to_have_count(0)
    page.select_option('#site-zones-form select[name="mode"]', "motorbike")
    expect(page.locator("#site-zones[data-stale]")).to_have_count(1)
    page.click("#site-zones-form button")
    expect(page.locator("#site-zones[data-stale]")).to_have_count(0)
    # Đổi điểm A thì vùng phục vụ cũ phải biến mất
    page.locator('[data-use="a"]').last.click()
    expect(page.locator("#site-zones")).to_be_empty()
    expect(page.locator("#local-sites path")).to_have_count(4)
    page.click("#site-clear")
    expect(page.locator("#local-sites path")).to_have_count(0)


def test_narrow_screen_keeps_map_and_opens_layers_as_tab(page: Page, live_server: str) -> None:
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(live_server)
    expect(page.locator("#map")).to_be_visible()
    expect(page.locator(".panel.left")).to_be_hidden()
    page.click('label[for="tab-layers"]')
    expect(page.locator('input[name="indicator"]').first).to_be_visible()
    expect(page.locator("#map")).to_be_visible()
    page.click('label[for="tab-rank"]')
    expect(page.locator(".panel.left")).to_be_hidden()
    for path in ("/", "/studio"):
        page.goto(live_server + path)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), path
