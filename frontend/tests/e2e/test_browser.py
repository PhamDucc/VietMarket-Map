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
import re
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit

import httpx
import pytest
import uvicorn
from playwright.sync_api import Browser, Page, Route, expect

from tests.conftest import TEST_PASSWORD

pytestmark = [pytest.mark.e2e, pytest.mark.backend]


@pytest.fixture(autouse=True)
def nothing_blocked_by_csp(page: Page) -> Iterator[None]:
    """Mọi kịch bản đều phải chạy được mà không bị chính sách nội dung chặn thứ gì."""
    blocked: list[str] = []
    page.on("console", lambda m: blocked.append(m.text) if "Content Security Policy" in m.text else None)
    yield
    assert not blocked, blocked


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
    page.check('input[name="terms"]')
    page.check('input[name="consent"]')
    page.click("main button")
    page.wait_for_url("**/account")
    expect(page.locator("main")).to_contain_text(email)
    expect(page.locator("main")).to_contain_text("0/5 lượt")
    cookie = next(c for c in page.context.cookies() if c["name"] == "vmm_session")
    assert cookie["httpOnly"] and cookie["sameSite"] == "Lax"
    page.click("button:has-text('Đăng xuất')")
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
        if route.request.method == "GET":  # trang xem lại đơn
            return route.continue_()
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
    page.check('input[name="terms"]')
    page.check('input[name="consent"]')
    page.click("main button")
    page.wait_for_url("**/pricing")

    page.click("text=Mua gói Pro")
    shot(page, "checkout")
    page.check('input[name="agree"]')
    page.click("text=Thanh toán qua VNPay")
    page.click("#back")
    page.wait_for_url("**/orders/VMM*")
    expect(page.locator("h1")).to_have_text("Thanh toán không thành công")
    expect(page.locator("main")).to_contain_text("Bạn đã hủy giao dịch")

    outcome["code"] = "00"
    page.click("text=Thử lại")
    page.click("text=Mua gói Pro")
    shot(page, "checkout")
    page.check('input[name="agree"]')
    page.click("text=Thanh toán qua VNPay")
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


def register(page: Page, server: str, next_url: str = "/") -> str:
    email = f"e2e-{time.time_ns()}@example.test"
    page.goto(f"{server}/register?next={next_url}")
    page.fill("#email", email)
    page.fill("#password", TEST_PASSWORD)
    page.check('input[name="terms"]')
    page.check('input[name="consent"]')
    page.click("main button")
    page.wait_for_url(server + next_url)
    return email


def test_policies_open_from_footer_register_and_checkout(page: Page, live_server: str) -> None:
    paths = ["/terms", "/privacy", "/refund"]
    for start in ("/", "/studio", "/pricing", "/register"):
        page.goto(live_server + start)
        links = page.locator(".site-footer nav a")
        assert [a.get_attribute("href") for a in links.all()] == paths, start
    for path in paths:
        page.goto(live_server + "/pricing")
        page.click(f'.site-footer a[href="{path}"]')
        page.wait_for_url("**" + path)
        expect(page.locator("h1")).to_have_count(1)
        for width in (1280, 390):
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (path, width)
            if shots := os.getenv("SHOTS"):
                page.screenshot(path=f"{shots}/{path[1:]}-{width}.png", full_page=True)
    for path in paths[:2]:
        page.goto(live_server + "/register")
        with page.expect_popup() as popup:
            page.click(f'main a[href="{path}"]')
        popup.value.wait_for_url("**" + path)
    for path in ("/", "/studio"):
        for width in (1280, 390):
            page.set_viewport_size({"width": width, "height": 900})
            page.goto(live_server + path)
            if path == "/" and width == 390:
                page.click('label[for="tab-layers"]')
            page.locator(".site-footer").scroll_into_view_if_needed()
            expect(page.locator(".site-footer")).to_be_in_viewport()
            shot(page, f"footer{'-studio' if path != '/' else ''}-{width}")


def test_change_password_then_delete_account(page: Page, live_server: str) -> None:
    email = register(page, live_server, "/account")
    page.click("text=Đổi mật khẩu")
    page.fill("#current", TEST_PASSWORD)
    page.fill("#new", "mat-khau-moi-hon")
    shot(page, "account-password")
    page.click("text=Lưu mật khẩu mới")
    expect(page.locator('main [role="status"]')).to_have_text("Đã đổi mật khẩu.")
    page.click("summary:has-text('Xóa tài khoản')")
    page.fill("#confirm", "sai-mat-khau")
    page.click("text=Xóa hẳn tài khoản")
    expect(page.locator('main [role="alert"]')).to_contain_text("không đúng")
    shot(page, "account-delete")
    page.fill("#confirm", "mat-khau-moi-hon")
    page.click("text=Xóa hẳn tài khoản")
    expect(page.locator("h1")).to_have_text("Đã xóa tài khoản")
    page.goto(live_server + "/login")
    page.fill("#email", email)
    page.fill("#password", "mat-khau-moi-hon")
    page.click("main button")
    expect(page.locator('main [role="alert"]')).to_contain_text("không đúng")


def shot(page: Page, name: str) -> None:
    if shots := os.getenv("SHOTS"):
        page.screenshot(path=f"{shots}/{name}.png")


def test_project_saved_here_opens_on_another_device(page: Page, live_server: str, browser: Browser) -> None:
    sign_in(page, live_server, "pro@example.test")
    page.fill("#search", "binh")
    page.click('#search-results [data-select-area="TEST-B"]')
    page.click('label[for="tab-rank"]')
    expect(page.locator("#rank-results .rank-list > li")).to_have_count(2)
    page.eval_on_selector(
        'input[name="competition"]',
        "e => { e.value = 0; e.dispatchEvent(new Event('input', {bubbles: true})); }",
    )
    expect(page.locator(".weights-now")).to_contain_text(re.compile(r" 0%\s*$"))
    if not page.locator(".rank-unknown[open]").count():
        page.click(".rank-unknown > summary")
    for code in ("TEST-A", "TEST-B"):
        page.check(f'#rank-results input[name="pin"][value="{code}"]')
        expect(page.locator(f'#rank-results input[value="{code}"]')).to_be_checked()
    expect(page.locator(".compare")).to_contain_text("So sánh 2 khu vực")
    page.click('label[for="tab-site"]')
    page.select_option('#site-recs-form [name="category"]', "food")
    page.select_option('#site-recs-form [name="radius_m"]', "800")
    page.click('label[for="tab-start"]')
    page.select_option('#start-form [name="group"]', "education")
    page.select_option('#start-form [name="budget"]', "50000")
    page.click('label[for="tab-site"]')
    page.select_option('#site-zones-form [name="mode"]', "motorbike")
    name = f"Dự án {time.time_ns()}"
    page.fill("#project-name", name)
    page.click("text=Lưu dự án")
    expect(page.locator("#project-state")).to_contain_text("Đã lưu")
    shot(page, "map-saved")

    other = browser.new_context(viewport={"width": 1280, "height": 900})
    try:
        device = other.new_page()
        errors: list[str] = []
        device.on("pageerror", lambda e: errors.append(str(e)))
        sign_in(device, live_server, "pro@example.test")
        device.goto(live_server + "/projects")
        shot(device, "projects")
        with device.expect_download() as got:
            device.locator("li", has_text=name).get_by_text("Tải PDF").click()
        assert got.value.suggested_filename == f"{name}.pdf"
        assert Path(got.value.path()).read_bytes().startswith(b"%PDF")
        device.click(f'h2 a:has-text("{name}")')
        expect(device.locator("#project-state")).to_contain_text("Đang mở")
        expect(device.locator("#site-ward-name")).to_have_text("Khu mẫu Bình")
        expect(device.locator('#site-recs-form [name="category"]')).to_have_value("food")
        expect(device.locator('#start-form [name="group"]')).to_have_value("education")
        expect(device.locator('#start-form [name="budget"]')).to_have_value("50000")
        expect(device.locator('#site-recs-form [name="radius_m"]')).to_have_value("800")
        expect(device.locator('#site-zones-form [name="mode"]')).to_have_value("motorbike")
        shot(device, "map-opened")
        device.click('label[for="tab-rank"]')
        expect(device.locator('input[name="competition"]')).to_have_value("0")
        expect(device.locator(".compare")).to_contain_text("So sánh 2 khu vực")

        device.goto(live_server + "/projects")
        row = device.locator(".project-list li", has_text=name)
        row.locator("summary", has_text="Đổi tên").click()
        row.locator('input[name="name"]').fill(name + " mới")
        shot(device, "projects-rename")
        row.locator("text=Lưu tên").click()
        row = device.locator(".project-list li", has_text=name + " mới")
        row.locator("summary", has_text="Xóa").click()
        row.locator("button", has_text="Xóa dự án").click()
        expect(device.locator("main")).not_to_contain_text(name)
        assert not errors
    finally:
        other.close()


def test_points_survive_save_and_sign_in(page: Page, live_server: str) -> None:
    """Khách đặt điểm rồi mới đăng nhập: không mất lựa chọn. Gói Miễn phí lưu một dự án."""
    a, b = [105.8, 21.03], [105.81, 21.04]
    draft = {"kind": "map", "ward": None, "ward_name": "", "a": a, "b": b, "pins": [], "name": "Nháp"}
    draft |= {"weights": {"size": 30, "access": 25, "demand": 25, "competition": 20}, "radius_m": 200}
    draft |= {"category": "retail", "zone_mode": "walk", "zone_direction": "outbound", "route_mode": "walk"}
    page.goto(live_server)
    page.evaluate("d => sessionStorage.setItem('vmm.draft', JSON.stringify(d))", draft)
    page.reload()
    expect(page.locator("#site-a")).to_contain_text("21.03")
    page.click("text=Lưu dự án")
    expect(page.locator("#project-state")).to_contain_text("Cần đăng nhập")
    page.click("#project-state >> text=Tạo tài khoản miễn phí")
    page.fill("#email", f"e2e-{time.time_ns()}@example.test")
    page.fill("#password", TEST_PASSWORD)
    page.check('input[name="terms"]')
    page.check('input[name="consent"]')
    page.click("main button")
    page.wait_for_url(live_server + "/")
    expect(page.locator("#site-b")).to_contain_text("105.81")
    expect(page.locator("#project-name")).to_have_value("Nháp")
    page.click("text=Lưu dự án")
    expect(page.locator("#project-state")).to_contain_text("Đã lưu")
    page.click("text=Lưu thành dự án mới")
    expect(page.locator("#project-state")).to_contain_text("lưu được 1 dự án")
    page.click("text=Lưu dự án")
    expect(page.locator("#project-state")).to_contain_text("Đã lưu")
    page.goto(live_server + "/projects")
    page.click(".project-list h2 a")
    expect(page.locator("#site-a")).to_contain_text("105.8")
    expect(page.locator('#site-zones-form [name="direction"]')).to_have_value("outbound")


def test_site_checks_are_saved_with_the_project(page: Page, live_server: str) -> None:
    """Bước Xác minh: lập danh sách từ dữ liệu thật của điểm A, ghi kết quả, lưu và mở lại."""
    sign_in(page, live_server, "pro@example.test")
    page.click('label[for="tab-site"]')
    page.click("#site-checks-form button")
    expect(page.locator("#site-checks")).to_contain_text("Chọn vị trí cửa hàng (A) trước")
    draft = {"kind": "map", "ward": None, "ward_name": "", "a": [105.785, 21.025], "b": None, "pins": []}
    draft |= {"weights": {"size": 30, "access": 25, "demand": 25, "competition": 20}, "radius_m": 400}
    draft |= {"category": "cafe", "zone_mode": "walk", "zone_direction": "inbound", "route_mode": "walk"}
    page.evaluate("d => sessionStorage.setItem('vmm.draft', JSON.stringify(d))", draft | {"name": "Nháp"})
    page.reload()
    expect(page.locator("#site-a")).to_contain_text("21.025")
    page.click("#site-checks-form button")
    expect(page.locator("#site-checks li h3")).to_have_count(6)
    expect(page.locator("#site-checks")).to_contain_text("2 quán cà phê trong 400 m")
    page.select_option('[data-check="competition"]', "issue")
    page.select_option('[data-check="access"]', "ok")
    page.select_option('[data-check="permits"]', "ok")
    page.select_option('[data-check="permits"]', "")
    name = f"Xác minh {time.time_ns()}"
    page.fill("#project-name", name)
    page.click("text=Lưu dự án")
    expect(page.locator("#project-state")).to_contain_text("Đã lưu")
    page.goto(live_server + "/projects")
    page.click(f'h2 a:has-text("{name}")')
    expect(page.locator('[data-check="competition"]')).to_have_value("issue")
    expect(page.locator('[data-check="access"]')).to_have_value("ok")
    expect(page.locator('[data-check="permits"]')).to_have_value("")
    shot(page, "site-checks")
    page.select_option('#site-recs-form [name="category"]', "food")
    expect(page.locator("#site-checks[data-stale]")).to_have_count(1)
    page.click("#site-clear")
    expect(page.locator("#site-checks")).to_be_empty()


def test_browser_plans_move_to_account(page: Page, live_server: str) -> None:
    sites = [{"name": "A", "lng": 105.8, "lat": 21.0}, {"name": "B", "lng": 105.82, "lat": 21.01}]
    plan = {"category": "cafe", "radius": 700, "sites": sites}
    plans = [{"name": "Máy 1", "plan": plan}, {"name": "Máy 2", "plan": plan}]
    register(page, live_server, "/studio")
    page.evaluate("p => localStorage.setItem('vmm.studio.v1.plans', JSON.stringify(p))", plans)
    page.reload()
    page.click('[data-tab="sites"]')
    page.click("text=Chuyển 2 phương án trên máy vào tài khoản")
    # Gói Miễn phí nhận một, phần còn lại không bị mất
    expect(page.locator("#status")).to_contain_text("Đã chuyển 1/2")
    left = page.evaluate("JSON.parse(localStorage.getItem('vmm.studio.v1.plans')).map(p => p.name)")
    assert left == ["Máy 2"]
    shot(page, "studio-import")
    page.goto(live_server + "/projects")
    page.click('h2 a:has-text("Máy 1")')
    expect(page.locator("#sites")).to_be_visible()
    expect(page.locator("#radius")).to_have_value("700")
    expect(page.locator('#points input[name="lat"]').nth(1)).to_have_value("21.01")


def test_grid_cell_is_saved_to_account(page: Page, live_server: str) -> None:
    ring = [[105.79, 21.03], [105.792, 21.03], [105.792, 21.032], [105.79, 21.03]]
    base = {"geometry": {"type": "Polygon", "coordinates": [ring]}, "confidence": "Tham khảo", "near": 3}
    cells = [
        {**base, "id": f"00166-{i}-7", "score": 90 - i, "other": i, "school": 100 * i, "nearest": []}
        for i in range(1, 5)
    ]
    holdout = dict.fromkeys(("sample", "hits", "hit_pct", "area_pct", "top", "ranked"), 0)
    page.route("**/api/v1/coffee/grid", lambda r: r.fulfill(json={"cells": cells, "holdout": holdout}))
    register(page, live_server, "/studio")
    page.click('[data-tab="demand"]')
    page.fill("#cg-max", "3")
    page.select_option("#cg-school", "400")
    page.select_option("#cg-cell", "00166-2-7")
    page.click("#cg-save")
    # Chờ đúng thông báo đã lưu: dòng có sẵn trên trang cũng chứa chữ "vào tài khoản"
    expect(page.locator("#cg-message")).to_contain_text("Đã lưu 00166-2-7 vào tài khoản")
    assert page.evaluate("localStorage.getItem('vietmarket.caugiay.v1')") is None
    page.goto(live_server + "/projects")
    page.click('h2 a:has-text("00166-2-7")')
    expect(page.locator("#cg-cell")).to_have_value("00166-2-7")
    expect(page.locator("#cg-max")).to_have_value("3")
    expect(page.locator("#cg-school")).to_have_value("400")


def test_grid_layer_on_the_map(page: Page, live_server: str) -> None:
    """Lưới trên bản đồ (dữ liệu giả): lọc gọi lại API, bấm ô xem chi tiết, đặt điểm A, tắt lớp."""

    def cell(i: int, **extra: object) -> dict:
        x, y = 105.79 + i * 0.0024, 21.03
        ring = [[x, y], [x + 0.0024, y], [x + 0.0024, y + 0.0022], [x, y + 0.0022], [x, y]]
        row = {"id": f"00166-{i}-7", "x": x + 0.0012, "y": y + 0.0011, "near": 8, "other": i, "school": 120}
        row |= {
            "geometry": {"type": "Polygon", "coordinates": [ring]},
            "score": 85.5,
            "confidence": "Tham khảo",
            "parts": [
                {"label": "hút khách", "points": 50.5, "max": 60},
                {"label": "ít cạnh tranh", "points": 35, "max": 40},
            ],
        }
        near = {"name": "Trường mẫu", "category": "education", "distance": 120, "x": x + 0.002, "y": y}
        return row | {"nearest": [near]} | extra

    cells = [
        cell(0),
        cell(1, score=None, parts=[], confidence="Thiếu điểm hút khách", school=None, nearest=[]),
    ]
    holdout = {"sample": 10, "hits": 1, "hit_pct": 10, "area_pct": 23.3, "top": 1, "ranked": 1}
    asked = []

    def answer(route: Route) -> None:
        asked.append(route.request.url)
        found = cells[:1] if "max_cafes=0" in route.request.url else cells
        route.fulfill(json={"cells": found, "total": 2, "holdout": holdout})

    page.route("**/api/v1/coffee/grid?*", answer)
    page.goto(live_server)
    expect(page.locator("#local-areas path")).to_have_count(2)
    page.click("#grid-panel summary")
    page.check("#grid-enabled")
    expect(page.locator("#local-grid path")).to_have_count(2)
    expect(page.locator("#local-grid path.weak")).to_have_count(1)
    expect(page.locator("#legend")).to_contain_text("Không đủ dữ liệu để chấm (1 ô)")
    expect(page.locator("#grid-check")).to_contain_text("1/10 điểm chuỗi")
    page.click('[data-cell="00166-1-7"]')
    expect(page.locator("#local-popup")).to_contain_text("chưa chấm điểm")
    expect(page.locator("#local-popup")).to_contain_text("chưa có dữ liệu")
    page.fill("#grid-cafes", "0")
    page.locator("#grid-cafes").blur()
    expect(page.locator("#grid-status")).to_contain_text("1/2 ô phù hợp")
    assert "max_cafes=0" in asked[-1]
    page.click('[data-cell="00166-0-7"]')
    expect(page.locator("#local-popup")).to_contain_text("Điểm 85,5")
    expect(page.locator("#local-popup")).to_contain_text("hút khách 50,5/60, ít cạnh tranh 35/40")
    # Bấm điểm hút khách: ô là cửa hàng A, điểm đó là điểm đi B, chỉ đường luôn
    sent = []

    def route_result(route: Route) -> None:
        sent.append(dict(parse_qsl(route.request.post_data or "")))
        route.fulfill(content_type="text/html", body="<p>Tuyến thử</p>")

    page.route("**/ui/route", route_result)
    hint = "s => getComputedStyle(document.querySelector(s), '::before').content"
    assert "Cần có cửa hàng A" in page.evaluate(hint, "#site-zones")
    page.click('#local-popup .cell-card li button:has-text("Trường mẫu, 120 m")')
    expect(page.locator("#tab-site")).to_be_checked()
    expect(page.locator("#site-b")).to_contain_text("105.792")
    expect(page.locator("#site-route")).to_contain_text("Tuyến thử")
    assert len(sent) == 1, sent
    expect(page.locator("#local-popup")).to_be_hidden()
    # Đã có điểm A thì lời nhắc chỉ việc tiếp theo, không đòi chọn A nữa
    assert "Bấm Tính vùng phục vụ" in page.evaluate(hint, "#site-zones")
    assert "Bấm Lập danh sách" in page.evaluate(hint, "#site-checks")
    page.click('[data-cell="00166-0-7"]')
    page.click("#local-popup .cell-card > button")
    expect(page.locator("#tab-site")).to_be_checked()
    expect(page.locator("#site-a")).to_contain_text("105.7912")
    page.uncheck("#grid-enabled")
    expect(page.locator("#local-grid path")).to_have_count(0)
    expect(page.locator("#legend")).not_to_contain_text("Điểm ô")


def test_grid_layer_reports_missing_data(page: Page, live_server: str) -> None:
    page.route("**/api/v1/coffee/grid?*", lambda r: r.fulfill(status=503, json={"detail": "x"}))
    page.goto(live_server)
    page.click("#grid-panel summary")
    page.check("#grid-enabled")
    expect(page.locator("#grid-status")).to_have_text("Máy chủ chưa có dữ liệu lưới Cầu Giấy.")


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


def test_move_between_admin_levels(page: Page, live_server: str) -> None:
    """Đường dẫn cấp trong hồ sơ đổi luôn cấp đang vẽ; tỉnh được thêm giả vì dữ liệu thử chỉ có hai khu."""

    def with_province(route: Route) -> None:
        data = route.fetch().json()
        top = data["features"][0]
        props = top["properties"] | {"geo_code": "01", "name": "Tỉnh mẫu", "level": "tinh"}
        data["features"].append(top | {"properties": props})
        route.fulfill(json=data)

    up = '<h2>Khu</h2><button data-select-area="01">Tỉnh mẫu</button>'
    down = '<h2>Tỉnh mẫu</h2><button data-show-level="xa_phuong">Xem xã, phường</button>'
    page.route("**/api/v1/regions", with_province)
    page.route("**/ui/regions/TEST-A/profile?*", lambda r: r.fulfill(content_type="text/html", body=up))
    page.route("**/ui/regions/01/profile?*", lambda r: r.fulfill(content_type="text/html", body=down))
    page.goto(live_server)
    expect(page.locator("#local-areas path")).to_have_count(2)
    page.fill("#search", "TEST-A")
    page.click('#search-results [data-select-area="TEST-A"]')
    page.click('#profile [data-select-area="01"]')
    expect(page.locator("#local-areas path")).to_have_count(1)
    expect(page.locator('#local-areas path.selected[data-code="01"]')).to_have_count(1)
    assert page.input_value("#area-level") == "tinh"
    page.click("#profile [data-show-level]")
    expect(page.locator("#local-areas path")).to_have_count(2)


def test_ranking_updates_when_weight_changes(page: Page, live_server: str) -> None:
    sign_in(page, live_server, "pro@example.test")
    page.click('label[for="tab-rank"]')
    expect(page.locator("#rank-results .rank-list > li")).to_have_count(2)
    page.locator('input[name="competition"]').fill("0")
    expect(page.locator("#rank-results .weights-now")).to_contain_text("Cạnh tranh (trừ điểm) 0%")
    page.click('button[type="reset"]')
    expect(page.locator("#rank-results .weights-now")).to_contain_text("Cạnh tranh (trừ điểm) 27%")


def test_compare_two_areas(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.click('label[for="tab-rank"]')
    expect(page.locator("#rank-results .rank-list > li")).to_have_count(2)
    page.check('input[name="pin"][value="TEST-A"]')
    expect(page.locator("#rank-results")).to_contain_text("Chọn thêm ít nhất một khu vực")
    page.click(".rank-unknown > summary")
    page.check('input[name="pin"][value="TEST-B"]')
    expect(page.locator("#rank-results .compare")).to_contain_text("So sánh 2 khu vực")
    expect(page.locator("#rank-results .compare")).to_contain_text("chưa đủ dữ liệu")
    expect(page.locator(".rank-unknown")).to_have_attribute("open", "")


def test_click_rank_name_opens_profile(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.click('label[for="tab-rank"]')
    page.click('#rank-results [data-select-area="TEST-A"]')
    expect(page.locator("#tab-profile")).to_be_checked()
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Á")


def test_four_steps_carry_the_choice(page: Page, live_server: str) -> None:
    """Chọn → Khám phá → So sánh → Xác minh; danh sách phường được giả lập để không phụ thuộc gói cà phê."""
    page.goto(live_server)
    expect(page.locator("#panel-start")).to_be_visible()
    expect(page.locator("#start-results")).to_contain_text("6/14 món mẫu trong 35.000 đ")
    page.select_option('#start-form [name="budget"]', "100000")
    expect(page.locator("#start-results")).to_contain_text("14/14 món mẫu")
    body = (
        '<button data-select-area="TEST-A">Khu</button><button data-compare="TEST-A,TEST-B">So sánh</button>'
    )
    page.route("**/ui/start?*", lambda r: r.fulfill(content_type="text/html", body=body))
    page.select_option('#start-form [name="group"]', "transit")
    with page.expect_request("**/ui/regions/TEST-A/profile?group=transit"):
        page.click('#start-results [data-select-area="TEST-A"]')
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Á")
    page.click('#panel-profile [data-tab-to="tab-rank"]')
    expect(page.locator("#panel-rank")).to_be_visible()
    page.click('label[for="tab-start"]')
    page.click("[data-compare]")
    expect(page.locator("#rank-results .compare")).to_contain_text("So sánh 2 khu vực")
    page.click('#panel-rank [data-tab-to="tab-site"]')
    with page.expect_request("**/ui/site-checks") as sent:
        page.click("#site-checks-form button")
    assert "group=transit" in (sent.value.post_data or "") and "budget=100000" in (sent.value.post_data or "")


def test_choices_survive_a_visit_to_studio(page: Page, live_server: str) -> None:
    """Sang Phân tích rồi quay về: còn nhóm khách, ngân sách, địa bàn, điểm A, B, danh sách so sánh và tab."""
    page.goto(live_server)
    page.wait_for_selector("#local-areas path", state="attached")
    page.select_option('#start-form [name="budget"]', "100000")
    page.select_option('#start-form [name="group"]', "transit")
    view = {"a": [105.8, 21.03], "b": [105.81, 21.04], "pins": ["TEST-A", "TEST-B"]}
    page.goto(live_server + "/studio")  # rời trang: lựa chọn được ghi lại
    saved = page.evaluate("JSON.parse(sessionStorage.getItem('vmm.view'))")
    assert (saved["group"], saved["budget"], saved["tab"]) == ("transit", 100000, "tab-start")
    page.evaluate("v => sessionStorage.setItem('vmm.view', JSON.stringify(v))", saved | view)

    page.click('.topbar a[href="/"]:not(.brand)')
    expect(page.locator("#panel-start")).to_be_visible()
    expect(page.locator("#start-results")).to_contain_text("14/14 món mẫu")
    page.locator("#rank-results [data-select-area='TEST-A']").first.evaluate("e => e.click()")
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Á")
    page.click('#profile a[href*="#overview"]')
    page.wait_for_url("**/studio#**")

    def kept() -> None:
        expect(page.locator('#start-form [name="group"]')).to_have_value("transit")
        expect(page.locator('#start-form [name="budget"]')).to_have_value("100000")
        expect(page.locator("#site-a")).to_contain_text("21.03")
        expect(page.locator("#site-b")).to_contain_text("21.04")
        expect(page.locator("#rank-results .compare")).to_contain_text("So sánh 2 khu vực")

    page.click('.topbar a[href="/"]:not(.brand)')
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Á")
    expect(page.locator("#panel-profile")).to_be_visible()
    kept()

    # Quay về bằng liên kết tới địa bàn khác: mở địa bàn đó, các lựa chọn còn lại vẫn giữ
    page.goto(live_server + "/studio")
    page.goto(live_server + "/#ward=TEST-B")
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Bình")
    kept()


def test_site_tab_keeps_open_and_reports_problems(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.click('label[for="tab-site"]')
    page.click("#site-recs-form button")
    expect(page.locator("#site-recs")).to_contain_text("Chọn một xã, phường")
    page.click("#site-zones-form button")
    expect(page.locator("#site-zones")).to_contain_text("Chọn vị trí cửa hàng")
    page.click("#site-route-form button")
    expect(page.locator("#site-route")).to_contain_text("Chọn cả cửa hàng (A) và điểm đi (B)")
    # Đặt A trong khu mẫu thì có hai vòng 400 m, 800 m; bỏ A thì hết
    page.goto(live_server + "/#a=105.785,21.025")
    page.reload()
    expect(page.locator("#local-sites path.ring")).to_have_count(2)
    expect(page.locator("#legend")).to_contain_text("Vòng 400 m, 800 m quanh A")
    page.click("#site-clear")
    expect(page.locator("#local-sites path.ring")).to_have_count(0)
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
    expect(page.locator("#local-sites path")).to_have_count(5)
    # Hai điểm cách nhau 0,01 độ kinh ở vĩ độ 21,03: khoảng 1,04 km đường thẳng
    expect(page.locator("#site-distance")).to_have_text("Đường thẳng A–B: 1,04 km")
    expect(page.locator("#local-sites path.straight")).to_have_count(1)
    page.click("#site-zones-form button")
    expect(page.locator("#local-sites path")).to_have_count(6)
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
    expect(page.locator("#local-sites path")).to_have_count(5)
    page.click("#site-clear")
    expect(page.locator("#local-sites path")).to_have_count(0)
    expect(page.locator("#site-distance")).to_be_hidden()


def test_narrow_screen_keeps_map_and_opens_layers_as_tab(page: Page, live_server: str) -> None:
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(live_server)
    expect(page.locator("#map")).to_be_visible()
    # OpenStreetMap yêu cầu luôn ghi nguồn, kể cả trên điện thoại
    expect(page.locator("#legend")).to_be_visible()
    expect(page.locator("#legend p").last).to_be_visible()
    expect(page.locator(".panel.left")).to_be_hidden()
    page.click('label[for="tab-layers"]')
    expect(page.locator('input[name="indicator"]').first).to_be_visible()
    # Dữ liệu thử không có địa giới Hà Nội nên không tính được mức chung: phải báo thiếu, không hiện 0
    page.check('input[name="indicator"][value="cafe_gap"]')
    expect(page.locator("#legend")).to_contain_text("Khoảng trống quán cà phê")
    expect(page.locator("#legend")).to_contain_text("Chưa có dữ liệu (2 địa bàn)")
    expect(page.locator("#map")).to_be_visible()
    page.click('label[for="tab-rank"]')
    expect(page.locator(".panel.left")).to_be_hidden()
    for path in ("/", "/studio", "/login", "/register", "/pricing"):
        page.goto(live_server + path)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), path


def test_market_filters_offer_only_real_sources_and_years(page: Page, live_server: str) -> None:
    layers = [{"key": k, "label": k, "points": 1, "total": 1} for k in ("business", "food")]
    summary = {"available": True, "layers": layers, "wards": []}
    many = {
        "sources": [
            {"key": "osm", "label": "OpenStreetMap", "count": 1200},
            {"key": "other", "label": "Khác", "count": 2},
        ],
        "years": [{"key": "2026", "label": "2026", "count": 1202}],
    }
    single = {"sources": many["sources"][:1], "years": many["years"]}
    asked: list[str] = []

    def answer(route: Route) -> None:
        url = route.request.url
        if "/summary" in url:
            return route.fulfill(json=summary)
        if "/facets" in url:
            return route.fulfill(json=single if "layer=food" in url else many)
        asked.append(url)
        return route.fulfill(json={"total": 0, "points": 0, "clusters": [], "items": [], "has_more": False})

    page.route("**/api/v1/expansion**", answer)
    page.goto(live_server)
    page.click("#market-panel summary")
    source, year = (
        page.locator('#market-filters [name="source"]'),
        page.locator('#market-filters [name="year"]'),
    )
    expect(source).to_be_enabled()
    expect(year).to_be_disabled()
    expect(year).to_contain_text("Chỉ có: 2026")
    source.select_option(label="OpenStreetMap (1.200)")
    expect(page.locator("#market-status")).to_contain_text("0 bản ghi")
    assert "source=osm" in asked[-1]
    expect(source).to_have_value("osm")
    # Đổi lớp: lựa chọn cũ không được âm thầm áp lên lớp mới
    page.select_option("#market-layer", "food")
    expect(source).to_be_disabled()
    expect(source).to_contain_text("Chỉ có: OpenStreetMap")
    expect(page.locator("#market-status")).to_contain_text("0 bản ghi")
    assert "layer=food" in asked[-1] and "source=osm" not in asked[-1]


FAKE_SDK = """
window.wemapgl = {
  Map: class {
    constructor(o) { window.fakeMap = this; this.on_ = {}; this.src = {}; this.box = document.getElementById(o.container); }
    on(name, fn) { (this.on_[name] ||= []).push(fn); }
    fire(name, ev) { (this.on_[name] || []).forEach((fn) => fn(ev)); }
    addControl() {} addLayer() {} resize() {} fitBounds() {}
    addSource(id, s) { this.src[id] = { data: s.data, setData(d) { this.data = d; } }; }
    getSource(id) { return this.src[id]; }
    getCanvas() { return this.box; }
    remove() { window.fakeMap = null; this.box.replaceChildren(); }
  },
  NavigationControl: class {},
  Marker: class {
    constructor(o) { this.el = o.element; this.el.pin = this; this.on_ = {}; }
    setLngLat(p) { this.at = Array.isArray(p) ? { lng: p[0], lat: p[1] } : p; return this; }
    getLngLat() { return this.at; }
    getElement() { return this.el; }
    addTo(m) { m.box.append(this.el); return this; }
    on(name, fn) { this.on_[name] = fn; }
    remove() { this.el.remove(); }
  },
};
"""


REPORT_SDK = """
window.wemapgl = { Map: class {
  constructor(o) { this.o = o; this.on_ = {}; window.shotOptions = o; }
  on(name, fn) { this.on_[name] = fn; if (window.refuse) setTimeout(() => fn({ error: { status: 403, message: "?key=bi-mat" } }), 50); }
  loaded() { return !window.refuse; } areTilesLoaded() { return true; }
  queryRenderedFeatures() { return [1]; }
  getCanvas() { const c = document.createElement("canvas");
    c.width = this.o.container.offsetWidth * devicePixelRatio; c.height = this.o.container.offsetHeight * devicePixelRatio;
    c.getContext("2d").fillRect(0, 0, c.width, c.height); return c; }
}};
"""


@pytest.mark.parametrize("refused", [False, True])
def test_report_is_drawn_on_wemap(page: Page, live_server: str, refused: bool) -> None:
    """SDK giả: ảnh gửi đúng khung và nhận về PDF có ảnh; WeMap từ chối thì vẫn tải được bản vẽ từ OSM."""
    from app.config import get_settings
    from app.main import app

    sign_in(page, live_server, "pro@example.test")
    page.goto(live_server + "/projects")
    content = {
        "kind": "map", "ward": "TEST-A", "a": [105.785, 21.035],
        "weights": {"size": 30, "access": 25, "demand": 25, "competition": 20},
    }  # fmt: skip
    saved = page.evaluate(
        """async (body) => (await (await fetch("/api/v1/projects", { method: "POST",
            headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json())""",
        {"name": "Báo cáo thử", "content": content},
    )
    page.add_init_script(REPORT_SDK + f"window.refuse = {str(refused).lower()};")
    settings = get_settings().model_copy(update={"wemap_access_token": "x", "offline_sdk": False})
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with page.expect_download() as got:
            page.goto(f"{live_server}/projects/{saved['id']}/report")
        data = Path(got.value.path()).read_bytes()
        assert got.value.suggested_filename == "Báo cáo thử.pdf"
        assert data.startswith(b"%PDF") and (b"/DCTDecode" in data) is not refused
        status = page.locator("#report-status")
        expect(status).to_contain_text("Không lấy được nền WeMap" if refused else "Đã tạo báo cáo")
        assert "bi-mat" not in page.content()
        page.set_viewport_size({"width": 390, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        app.dependency_overrides.pop(get_settings)


def test_report_falls_back_when_upload_is_too_slow(page: Page, live_server: str) -> None:
    """Máy chủ không trả lời kịp: báo đang chờ, rồi tự tải bản vẽ từ OSM thay vì treo trang."""
    from app.config import get_settings
    from app.main import app

    sign_in(page, live_server, "pro@example.test")
    saved = page.evaluate(
        """async (body) => (await (await fetch("/api/v1/projects", { method: "POST",
            headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json())""",
        {
            "name": "Mạng chậm",
            "content": {
                "kind": "map", "ward": "TEST-A", "a": [105.785, 21.035],
                "weights": {"size": 30, "access": 25, "demand": 25, "competition": 20},
            },
        },
    )  # fmt: skip
    # Rút ngắn thời gian chờ để test nhanh; đường gửi ảnh không bao giờ trả lời
    page.add_init_script(
        REPORT_SDK
        + """const later = window.setTimeout, limit = AbortSignal.timeout.bind(AbortSignal);
        window.setTimeout = (fn, ms) => later(fn, ms === 6000 ? 100 : ms);
        AbortSignal.timeout = (ms) => { window.askedLimit = ms; return limit(1500); };"""
    )
    page.route("**/report.pdf?saved=*", lambda route: None)
    settings = get_settings().model_copy(update={"wemap_access_token": "x", "offline_sdk": False})
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with page.expect_download() as got:
            page.goto(f"{live_server}/projects/{saved['id']}/report")
            expect(page.locator("#report-status")).to_contain_text("Vẫn đang tạo báo cáo")
        assert Path(got.value.path()).read_bytes().startswith(b"%PDF")
        expect(page.locator("#report-status")).to_contain_text("Gửi ảnh bản đồ quá lâu")
        assert page.evaluate("askedLimit") == 45000
    finally:
        app.dependency_overrides.pop(get_settings)


def test_studio_sites_are_picked_on_the_map(page: Page, live_server: str) -> None:
    """SDK giả: kiểm tra ô nhập và bản đồ luôn khớp nhau. Nền WeMap thật phải thử tay."""
    page.add_init_script(FAKE_SDK)
    page.goto(live_server + "/studio")
    page.evaluate("Object.assign(STUDIO_MAP, { mode: 'online', token: 'x' })")
    assert page.evaluate("window.fakeMap === undefined")
    page.click('[data-tab="sites"]')
    page.wait_for_function("window.fakeMap")
    expect(page.locator(".place").first).to_be_hidden()
    page.evaluate("fakeMap.fire('style.load')")
    pins = page.locator("#site-map .site-pin")
    expect(pins).to_have_text(["1", "2"])
    # Bấm bản đồ khi chưa chọn mặt bằng thì không đổi gì
    page.evaluate("fakeMap.fire('click', { lngLat: { lng: 105.9, lat: 21.1 } })")
    expect(page.locator('#points [name="lng"]').first).to_have_value("105.837")
    page.click("#addSite")
    expect(page.locator("#site-map-note")).to_contain_text("đặt mặt bằng 3")
    page.evaluate("fakeMap.fire('click', { lngLat: { lng: 105.81234567, lat: 21.0123 } })")
    expect(pins).to_have_text(["1", "2", "3"])
    third = page.locator("#points .point").nth(2)
    expect(third.locator('[name="lng"]')).to_have_value("105.812346")
    expect(third.locator('[name="name"]')).to_have_value("Mặt bằng 3")
    page.evaluate("""() => { const p = document.querySelectorAll('#site-map .site-pin')[2].pin;
        p.setLngLat({ lng: 105.82, lat: 21.02 }); p.on_.dragend(); }""")
    expect(third.locator('[name="lng"]')).to_have_value("105.820000")
    page.locator("#points .point").first.locator("text=Bỏ").click()
    expect(pins).to_have_text(["1", "2"])
    assert page.evaluate("fakeMap.src.rings.data.features.length") == 2
    # WeMap từ chối: báo mã lỗi, không lộ lỗi gốc, vẫn nhập tay được
    page.evaluate("fakeMap.fire('error', { error: { status: 403, message: 'https://x/?key=bi-mat' } })")
    expect(page.locator("#site-map-note")).to_contain_text("WeMap từ chối truy cập (403)")
    expect(page.locator("#site-map")).to_be_hidden()
    expect(page.locator("#points .point")).to_have_count(2)
    assert "bi-mat" not in page.content()


def test_points_cluster_on_the_local_map(page: Page, live_server: str) -> None:
    """Nhìn xa thì gộp thành cụm có số, bấm thì phóng vào tới khi tách hết; lọc nhóm thì số đổi theo."""

    def point(i: int, category: str) -> dict:
        at = [105.79 + i % 5 * 0.0004, 21.03 + i // 5 * 0.0004]
        return {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": at},
            "properties": {"id": i, "name": f"Điểm {i}", "category": category},
        }

    points = [point(i, "cafe") for i in range(12)] + [point(i, "food") for i in range(12, 20)]
    body = {"type": "FeatureCollection", "features": points, "total": 20, "has_more": False}
    page.route("**/api/v1/pois?*", lambda route: route.fulfill(json=body))
    page.goto(live_server + "/")
    page.wait_for_selector("#local-areas path", state="attached")
    # Lớp doanh nghiệp tắt lúc mở trang
    expect(page.locator("#local-dots circle")).to_have_count(0)
    expect(page.locator("#company-city")).to_have_count(1)
    cafe, food = page.locator("[name=cat][value=cafe]"), page.locator("[name=cat][value=food]")
    cafe.check()
    marks = page.locator("#local-clusters-pois circle")
    label = page.locator("#local-clusters-pois text")
    for _ in range(4):
        page.click("#local-minus")
    expect(label).to_have_text(["12"])
    expect(marks).to_have_attribute("fill", "#B4532A")
    food.check()
    expect(label).to_have_text(["20"])
    expect(marks).to_have_attribute("fill", "#4A5A55")
    assert page.locator("#local-pois path").count() == 0
    for _ in range(12):
        if not marks.count():
            break
        marks.first.dispatch_event("click")
    expect(marks).to_have_count(0)
    # Tách hết: mỗi nhóm một đường vẽ, đủ 20 chấm
    drawn = "() => [...document.querySelectorAll('#local-pois path')].map(p => p.getAttribute('d').split('M').length - 1)"
    assert sorted(page.evaluate(drawn)) == [8, 12]


def test_new_blocks_fit_a_phone(page: Page, live_server: str) -> None:
    """Khổ 390px: ba khối mới không tràn ngang, cụm thị trường không đè nhau, bảng tra cứu đọc dọc."""
    page.set_viewport_size({"width": 390, "height": 844})
    row = {
        "id": "a1", "name": "Quán thử", "address": "1 Phố Thử", "subtype": "cafe", "category": "company",
        "layer": "business", "ward": "00166", "ward_name": "Phường Cầu Giấy", "score": 0.9, "batch": 1,
        "source": "Nguồn thử", "license": "ODbL", "observed": "2026", "verified": 0, "price": None, "area": None,
    }  # fmt: skip
    near = [{**row, "id": f"n{i}", "lon": 105.79 + i * 0.00002, "lat": 21.03} for i in range(6)]
    summary = {
        "available": True, "total": 9, "points": 9, "wards": [["00166", "Phường Cầu Giấy"]], "batches": [],
        "layers": [{"key": "business", "label": "Doanh nghiệp", "points": 9}], "reviews": [], "sources": [],
    }  # fmt: skip
    found = {"total": 6, "points": 6, "layer": "business", "clusters": [], "items": near, "has_more": False}
    page.route("**/api/v1/expansion/summary", lambda r: r.fulfill(json=summary))
    page.route("**/api/v1/expansion/facets?*", lambda r: r.fulfill(json={"sources": [], "years": []}))
    page.route("**/api/v1/expansion?*", lambda r: r.fulfill(json=found))

    def fits() -> bool:
        return page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

    page.goto(live_server + "/studio#expansion")
    expect(page.locator("#market-results tbody tr")).to_have_count(6)
    assert fits()
    assert page.evaluate("(e => e.scrollWidth <= e.clientWidth)(document.querySelector('#market-results'))")
    page.click('[data-tab="demand"]')
    page.wait_for_selector("#coffee-root", state="visible")
    assert fits()
    page.click('.jump a[href="#menu"]')
    expect(page.locator("#demand")).to_be_visible()

    # Bản đồ: 252 cụm của máy chủ được gộp tới khi không cụm nào trùm tâm cụm khác, tổng số giữ nguyên
    def spread(route: Route) -> None:
        w, south, e, n = map(float, parse_qs(urlsplit(route.request.url).query)["bbox"][0].split(","))
        clusters = [
            {"lon": w + (e - w) * (x + 0.5) / 18, "lat": south + (n - south) * (y + 0.5) / 14, "count": 1530}
            for x in range(18)
            for y in range(14)
        ]
        total = 252 * 1530
        route.fulfill(json={**found, "total": total, "points": total, "items": [], "clusters": clusters})

    page.unroute("**/api/v1/expansion?*")
    page.route("**/api/v1/expansion?*", spread)
    page.goto(live_server + "/")
    page.wait_for_selector("#local-areas path", state="attached")
    page.click('label[for="tab-layers"]')
    page.click("#market-panel > summary")
    page.check("#market-enabled")
    pins = page.locator("#market-pins button")
    expect(pins.first).to_be_attached()
    shown = pins.evaluate_all(
        "els => els.map(e => [parseFloat(e.style.left), parseFloat(e.style.top), parseInt(e.title.replaceAll('.', ''))])"
    )
    assert sum(n for _, _, n in shown) == 252 * 1530 and len(shown) < 252
    apart = [abs(a[0] - b[0]) + abs(a[1] - b[1]) for i, a in enumerate(shown) for b in shown[:i]]
    assert not apart or min(apart) > 14
    assert fits()


def test_links_between_map_and_studio(page: Page, live_server: str) -> None:
    """Mỗi tab Phân tích mở được đúng chỗ trên bản đồ và ngược lại; lựa chọn không gửi lên máy chủ."""
    asked: list[str] = []
    page.on("request", lambda r: asked.append(r.url) if r.is_navigation_request() else None)
    pressed = page.locator('[data-tab][aria-pressed="true"]')
    # DB mẫu không có xã/phường Hà Nội nên trả số giả lập cho hai khu mẫu
    wards = [
        {"ward": code, "name": name, "population": 20000, "area_km2": 1.5, "competitors": n}
        | {"competitor_ids": [], "per_10k": 1.5, "per_km2": 2, "segments": {}, "signals": 3, "pois": 9}
        | {"orders": None, "demand": 50 + n, "sensitivity": None, "with_orders": None, "revision": "x"}
        for code, name, n in [("TEST-A", "Khu mẫu Á", 3), ("TEST-B", "Khu mẫu Bình", 1)]
    ]
    body = {"wards": wards, "category": "cafe", "period": None, "coverage": 0, "comparable": False}
    body |= {"validation": {"n": 0, "rho": None, "note": ""}, "complete": False, "method": "", "prices": None}
    page.route("**/api/v1/studio/dashboard", lambda r: r.fulfill(json=body))

    # Tổng quan -> hồ sơ phường -> trở lại Tổng quan với phường đó
    page.goto(live_server + "/studio")
    page.locator("#areas button").first.click()
    page.locator("#areas button").nth(1).click()
    names = page.locator("#picked td:first-child > span").evaluate_all(
        "els => els.map(e => e.firstChild.data)"
    )
    expect(page.locator("#mapCompare")).to_be_visible()
    page.locator("#picked a").first.click()
    expect(page.locator("#profile h2")).to_have_text(names[0])
    page.click('#profile a[href*="#overview"]')
    expect(page.locator("#picked td:first-child > span")).to_have_count(1)
    expect(page.locator("#picked")).to_contain_text(names[0])

    # So sánh hai nơi trên bản đồ, rồi mang cả hai về Phân tích
    page.locator('#areas button[aria-pressed="false"]').first.click()
    page.click("#mapCompare")
    expect(page.locator("#rank-results .compare thead th")).to_have_count(3)
    page.click("#rank-results .compare a")
    expect(page.locator("#picked td:first-child > span")).to_have_count(2)

    # Mặt bằng -> cửa hàng A ở tab Vị trí -> mang A về, để trống nơi thứ hai
    page.click('[data-tab="sites"]')
    page.locator("#points .on-map").first.click()
    expect(page.locator("#site-a")).to_have_text("Vĩ độ 21.025, kinh độ 105.837")
    page.click("#site-studio")
    expect(pressed).to_have_text("Mặt bằng")
    expect(page.locator('#points [name="name"]').first).to_have_value("Cửa hàng A")
    expect(page.locator('#points [name="lng"]').first).to_have_value("105.837")
    expect(page.locator('#points [name="lng"]').nth(1)).to_have_value("")
    expect(page.locator("#points .on-map").nth(1)).to_be_hidden()
    assert not [u for u in asked if "105.837" in u.split("#")[0]]

    # Đổi tab rồi tải lại vẫn ở tab đó; giá trị sai trong liên kết bị bỏ qua
    page.click('[data-tab="alerts"]')
    page.reload()
    expect(pressed).to_contain_text("Theo dõi")
    page.goto("about:blank")
    page.goto(live_server + "/studio#sites&site=1,2,x&category=khong-co&ward=khong-co")
    expect(page.locator('#points [name="lng"]').first).to_have_value("105.837")
    expect(page.locator("#category")).to_have_value("cafe")
    expect(page.locator("#areas button")).to_have_count(2)
    expect(page.locator("#picked td")).to_have_count(0)
    page.evaluate("sessionStorage.clear()")
    page.goto("about:blank")
    page.goto(live_server + "/#a=1,2&ward=abc")
    page.wait_for_selector("#local-areas path", state="attached")
    expect(page.locator("#site-a")).to_have_text("chưa chọn")


def test_missing_directory_keeps_linked_ward(page: Page, live_server: str) -> None:
    """Bản công khai không có danh bạ: mở trang không tự bật lớp cũ, vì việc đó kéo khung nhìn khỏi phường."""
    page.route("**/api/v1/expansion/summary", lambda r: r.fulfill(json={"available": False}))
    page.goto(live_server + "/#ward=TEST-A")
    expect(page.locator("#profile h2")).to_have_text("Khu mẫu Á")
    view = page.locator("#local-map svg").get_attribute("viewBox")
    page.evaluate("window.defaultDirectory()")
    expect(page.locator("#market-status")).to_contain_text("Chưa có dữ liệu mở rộng")
    expect(page.locator("#company-layers input:checked")).to_have_count(0)
    assert page.locator("#local-map svg").get_attribute("viewBox") == view


def test_quick_guide_leads_to_tabs_and_folds_after_sign_in(page: Page, live_server: str) -> None:
    page.goto(live_server)
    guide = page.locator("details.guide")
    expect(guide).to_have_attribute("open", "")
    guide.locator('[data-tab-to="tab-rank"]').click()
    expect(page.locator("#panel-rank")).to_be_visible()
    page.click('label[for="tab-start"]')
    guide.locator("summary").click()
    expect(guide.locator("ol")).to_be_hidden()
    sign_in(page, live_server, "pro@example.test")
    page.goto(live_server)
    expect(guide).not_to_have_attribute("open", "")


def test_unknown_page_leads_back_to_the_map(page: Page, live_server: str) -> None:
    page.goto(live_server + "/khong-co-trang-nay")
    expect(page.locator("h1")).to_have_text("Không tìm thấy trang")
    page.click("text=Về bản đồ")
    expect(page.locator("#map")).to_be_visible()
