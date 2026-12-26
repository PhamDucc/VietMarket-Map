"""Road viewport integration against the local Hanoi deployment, with no vendor traffic."""

import argparse
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def check(url: str, channel: str | None) -> None:
    if urlsplit(url).hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Local deployment only")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel)
        try:
            page = browser.new_page(viewport={"width": 1480, "height": 930}, service_workers="block")
            errors: list[str] = []
            calls: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url + "/") else r.abort())
            page.on("request", lambda r: calls.append(r.url) if "/api/v1/roads?" in r.url else None)
            page.goto(url + "/?map=local&companies=all")
            page.wait_for_selector("#local-areas path", state="attached")
            page.wait_for_selector("#local-dots circle", state="attached")
            page.evaluate("document.querySelectorAll('details.group').forEach(d => { d.open = true })")
            page.check("#roads-enabled")
            assert not calls
            page.select_option("#roads-mode", "alley")
            page.select_option("#company-ward", "00166")
            page.wait_for_selector("#local-roads path.alley", state="attached")
            n = page.locator("#local-roads path").count()
            assert n == page.locator("#local-roads path.alley").count() and n <= 6000
            assert all("bbox=" in u and "alley=true" in u and "hanoi_only=true" in u for u in calls)
            page.fill("#roads-query", "khongcotenduongnaynhe")
            page.wait_for_function(
                "()=>document.querySelector('#roads-status').innerText.includes('Không tìm')"
            )
            assert not page.locator("#local-roads path").count()
            page.fill("#roads-query", "")
            page.select_option("#roads-mode", "main")
            page.wait_for_selector("#local-roads path.street", state="attached")
            page.select_option("#roads-mode", "all")
            page.wait_for_selector("#local-roads path.alley", state="attached")
            page.click("#local-home")
            assert not page.locator("#local-roads path").count()
            page.uncheck("#roads-enabled")
            assert not errors, errors
            print("Hanoi ward 00166 alley segments", n, "viewport requests", len(calls))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--channel")
    opts = parser.parse_args()
    check(opts.url.rstrip("/"), opts.channel)
