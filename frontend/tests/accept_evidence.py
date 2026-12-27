"""Check Hanoi directory filters and demand scenarios against a local deployment."""

import argparse
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def check(origin: str, channel: str | None) -> None:
    if urlsplit(origin).hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Local deployment only")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel)
        try:
            page = browser.new_page(service_workers="block")
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route(
                "**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort()
            )
            page.goto(origin + "/?companies=all")
            status = page.locator("#company-status")
            expect(status).to_contain_text("Tổng ", timeout=30000)
            page.evaluate("document.querySelectorAll('details.group').forEach(d => { d.open = true })")
            for key, tiers in [("verified", "V"), ("strong", "VA")]:
                page.click("#company-" + key)
                count = page.evaluate(
                    """async tiers=>(await (await fetch(
                  '/api/v1/companies/map?limit=1&'+[...tiers].map(t=>'tier='+t).join('&'))).json()).total""",
                    tiers,
                )
                assert count > 0
                shown = f"{count:,}".replace(",", ".")
                expect(status).to_contain_text(f"Tổng {shown} hồ sơ", timeout=30000)
                print(key, count)
            page.goto(origin + "/studio")
            page.click('[data-tab="demand"]')
            expect(page.locator("#validation")).to_contain_text("0 / 126", timeout=30000)
            expect(page.locator("#signals")).to_contain_text("80%")
            page.fill("#price", "35000")
            expect(page.locator("#price-groups tbody tr")).to_have_count(4)
            codes = page.locator("#ward option").evaluate_all("els=>els.slice(0,5).map(el=>el.value)")
            page.fill("#period", "2026-01")
            page.fill("#csv", "\n".join(f"{code},{i}" for i, code in enumerate(codes)))
            page.click("#orders .primary")
            expect(page.locator("#validation")).to_contain_text("5 / 126", timeout=30000)
            expect(page.locator("#validation")).to_contain_text("Spearman =")
            page.click("#resetOrders")
            expect(page.locator("#validation")).to_contain_text("0 / 126", timeout=30000)
            page.click('[data-tab="review"]')
            expect(page.locator("#firms tbody tr").first).to_be_visible(timeout=30000)
            page.select_option("#accuracy", "check")
            expect(page.locator("#firms")).to_contain_text("60 m", timeout=30000)
            print(page.inner_text("#coverage"))
            page.select_option("#accuracy", "verified")
            expect(page.locator("#firms")).to_contain_text("Đã duyệt địa chỉ", timeout=30000)
            page.select_option("#accuracy", "")
            expect(page.locator("#firms")).not_to_contain_text("Đã duyệt địa chỉ", timeout=30000)
            page.select_option("#industry-basis", "name_keyword")
            expect(page.locator("#firms tbody tr").first).to_contain_text(
                page.locator("#industry-basis option:checked").inner_text().split()[0], timeout=30000
            )
            print(page.inner_text("#coverage"))
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8080")
    parser.add_argument("--channel")
    opts = parser.parse_args()
    check(opts.origin.rstrip("/"), opts.channel)
