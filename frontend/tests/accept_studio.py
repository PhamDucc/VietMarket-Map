"""Smoke test a loaded Hanoi frontend with external browser requests blocked."""

import argparse
from urllib.parse import urlsplit

from playwright.sync_api import Page, Route, sync_playwright

FONT_HOSTS = {"fonts.googleapis.com", "fonts.gstatic.com"}


def accept(page: Page, url: str) -> None:
    if urlsplit(url).hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Use a local Hanoi deployment")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def limit(route: Route) -> None:
        if route.request.url.startswith(url + "/") and "wemap" not in route.request.url.lower():
            route.continue_()
        elif urlsplit(route.request.url).hostname in FONT_HOSTS:
            route.abort()  # phông chữ là trang trí: thiếu nó trang vẫn phải chạy đủ
        else:
            errors.append("Unexpected URL")
            route.abort()

    page.route("**/*", limit)
    page.set_default_timeout(30000)
    page.goto(url + "/studio")
    page.wait_for_selector("#areas tbody tr")
    assert page.locator("#areas tbody tr").count() == 126
    page.click("#bars button:nth-child(1)")
    page.click("#bars button:nth-child(2)")
    assert page.locator("#picked tbody tr").count() == 2

    def tab(s: str) -> None:
        page.click('[data-tab="' + s + '"]')

    tab("alerts")
    page.click("#subscribe")
    assert page.locator("#watch p").count() == 2
    page.evaluate(
        """() => {let k='vmm.studio.v1.watch',w=JSON.parse(localStorage.getItem(k));w[0].revision='different';w[0].ids=[];localStorage.setItem(k,JSON.stringify(w))}"""
    )
    page.click("#reload")
    page.wait_for_selector("#events h4")
    page.click("#ack")
    tab("demand")
    page.fill("#period", "2025-01")
    page.fill("#csv", "ma_xa,so_don\n00004,0\n00008,25")
    page.click("#orders button.primary")
    page.wait_for_function("document.querySelector('#orderNote').textContent.includes('2 địa bàn')")
    page.fill("#price", "47000")
    assert page.locator("#prices tbody tr").count() > 8
    tab("sites")
    page.fill("#planName", "Demo")
    page.click("#savePlan")
    page.wait_for_selector("#siteResult tbody tr")
    assert page.locator("#siteResult tbody tr").count() == 2
    page.reload()
    page.wait_for_selector("#areas tbody tr")
    tab("sites")
    page.select_option("#plans", label="Demo")
    page.wait_for_selector("#siteResult tbody tr")
    for kind in ("Pdf", "Xlsx"):
        with page.expect_download() as event:
            page.click("#export" + kind)
        assert event.value.path().read_bytes().startswith(b"%PDF" if kind == "Pdf" else b"PK")
    tab("review")
    page.wait_for_selector("#queue tbody tr")
    page.fill("#budget", "4")
    page.click("#batch button")
    page.wait_for_function("document.querySelectorAll('#queue tbody tr').length==4")
    page.click("#queue tbody tr:first-child button")
    page.wait_for_function("document.querySelectorAll('#firms tbody tr').length==1")
    page.set_viewport_size(dict(width=390, height=844))
    for view in ["review", "sites", "alerts", "demand", "overview"]:
        tab(view)
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"), view

    assert not errors, errors
    print(
        "All 7 features, 126 wards, 2 browser exports, alerts, batch simulation & mobile OK. No external requests."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default="http://localhost:8080")
    p.add_argument("--channel", default=None)
    opts = p.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, channel=opts.channel)
        try:
            accept(browser.new_page(viewport={"width": 1390, "height": 970}), opts.url.rstrip("/"))
        finally:
            browser.close()
