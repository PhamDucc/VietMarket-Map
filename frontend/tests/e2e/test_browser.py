"""Chạy kịch bản trên trình duyệt thật (Playwright). Không dùng token WeMap, nên kiểm tra
các bảng HTMX và map.js ở chế độ chưa có bản đồ. Cần mạng để tải HTMX từ CDN.

Cần backend đang chạy với dữ liệu mẫu (xem tests/conftest.py):
  uv run playwright install chromium
  TEST_BACKEND_URL=http://127.0.0.1:8001 uv run pytest -m e2e
"""

import hashlib
import hmac
import html
import os
import socket
import threading
import time
from collections.abc import Iterator
from urllib.parse import parse_qsl, urlencode, urlsplit

import httpx
import pytest
import uvicorn
from playwright.sync_api import Page, Route, expect

from tests.conftest import TEST_PASSWORD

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


def sign_in(page: Page, server: str, email: str) -> None:
    page.goto(server + "/login?next=/")
    page.fill("#email", email)
    page.fill("#password", TEST_PASSWORD)
    page.click("main button")
    page.wait_for_url(server + "/")


def test_register_logout_login(page: Page, live_server: str) -> None:
    email = f"e2e-{time.time_ns()}@example.test"
    page.goto(live_server + "/register")
    page.fill("#email", email)
    page.fill("#password", TEST_PASSWORD)
    page.check('input[name="consent"]')
    page.click("main button")
    page.wait_for_url("**/account")
    expect(page.locator("main")).to_contain_text(email)
    expect(page.locator("main")).to_contain_text("0/5 lượt")
    cookie = next(c for c in page.context.cookies() if c["name"] == "vmm_session")
    assert cookie["httpOnly"] and cookie["sameSite"] == "Lax"
    page.click("text=Đăng xuất")
    page.wait_for_url(live_server + "/")
    expect(page.locator(".usernav")).to_contain_text("Đăng nhập")
    sign_in(page, live_server, email)
    expect(page.locator(".usernav")).to_contain_text("Tài khoản")


def vnpay_result(pay_url: str, code: str) -> str:
    """Tham số VNPay gửi về cho đơn trong pay_url, ký bằng khóa giả mà backend test đang dùng."""
    sent = dict(parse_qsl(urlsplit(pay_url).query))
    fields = {k: sent[k] for k in ("vnp_Amount", "vnp_OrderInfo", "vnp_TmnCode", "vnp_TxnRef")}
    fields |= {"vnp_BankCode": "NCB", "vnp_ResponseCode": code, "vnp_TransactionNo": "14422574"}
    fields["vnp_TransactionStatus"] = "00" if code == "00" else "02"
    text = urlencode(sorted(fields.items()))
    return (
        f"{text}&vnp_SecureHash={hmac.new(b'khoa-gia-cho-test', text.encode(), hashlib.sha512).hexdigest()}"
    )


def test_buy_pro_and_use_it(page: Page, live_server: str) -> None:
    if not httpx.get(os.environ["TEST_BACKEND_URL"] + "/api/v1/plans").json()["payment_open"]:
        pytest.skip("Backend test chưa đặt khóa VNPay giả (VNPAY_TMN_CODE, VNPAY_HASH_SECRET)")
    outcome = {"code": "24"}

    def gateway(route: Route) -> None:
        # Playwright không chặn được yêu cầu sau chuyển hướng, nên đọc địa chỉ VNPay từ phản hồi /checkout
        pay_url = route.fetch(max_redirects=0).headers["location"]
        assert pay_url.startswith("https://sandbox.vnpayment.vn/paymentv2/vpcpay.html?")
        query = vnpay_result(pay_url, outcome["code"])
        if outcome["code"] == "00":  # VNPay báo máy chủ trước, rồi mới đưa người dùng về
            assert httpx.get(f"{live_server}/payment/ipn?{query}").json()["RspCode"] == "00"
        target = f"{live_server}/payment/return?{query}"
        route.fulfill(content_type="text/html", body=f'<a id="back" href="{html.escape(target)}">Quay về</a>')

    page.route("**/checkout", gateway)
    page.goto(live_server + "/register?next=/pricing")
    page.fill("#email", f"e2e-{time.time_ns()}@example.test")
    page.fill("#password", TEST_PASSWORD)
    page.check('input[name="consent"]')
    page.click("main button")
    page.wait_for_url("**/pricing")

    page.click("text=Mua gói Pro")
    page.click("#back")
    page.wait_for_url("**/orders/VMM*")
    expect(page.locator("h1")).to_have_text("Thanh toán không thành công")
    expect(page.locator("main")).to_contain_text("Bạn đã hủy giao dịch")

    outcome["code"] = "00"
    page.click("text=Thử lại")
    page.click("text=Mua gói Pro")
    page.click("#back")
    page.wait_for_url("**/orders/VMM*")
    expect(page.locator("h1")).to_have_text("Thanh toán thành công")
    if shots := os.getenv("SHOTS"):
        page.screenshot(path=f"{shots}/order.png", full_page=True)
        page.goto(live_server + "/account")
        page.screenshot(path=f"{shots}/account.png", full_page=True)
        page.goto(live_server + "/pricing")
        page.screenshot(path=f"{shots}/pricing.png", full_page=True)
    page.goto(live_server)
    page.click('label[for="tab-rank"]')
    expect(page.locator('input[name="competition"]')).to_be_enabled()


def test_visitor_is_invited_to_sign_in_and_upgrade(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.click('label[for="tab-rank"]')
    expect(page.locator("#rank-results .rank-list > li")).to_have_count(2)
    expect(page.locator('input[name="competition"]')).to_be_disabled()
    page.fill("#search", "binh")
    page.click('#search-results [data-select-area="TEST-B"]')
    page.click('label[for="tab-site"]')
    # Mã địa bàn mẫu không phải 5 chữ số nên backend trả 422; thay bằng mã đúng dạng
    page.eval_on_selector('#site-recs-form [name="ward"]', "e => e.value = '00166'")
    page.click("#site-recs-form button")
    expect(page.locator("#site-recs")).to_contain_text("cần đăng nhập")
    page.goto(live_server + "/studio")
    page.click(".export a")
    expect(page.locator("main")).to_contain_text("Gói dịch vụ")


def test_search_then_open_profile(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.fill("#search", "binh")
    page.click('#search-results [data-select-area="TEST-B"]')
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Bình")
    expect(page.locator("#profile")).to_contain_text("chưa có dữ liệu")
    expect(page.locator("#search")).to_have_value("")


def test_ranking_updates_when_weight_changes(page: Page, live_server: str) -> None:
    sign_in(page, live_server, "pro@example.test")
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
    for path in ("/", "/studio", "/login", "/register", "/pricing"):
        page.goto(live_server + path)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), path
