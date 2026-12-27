"""Validate the offline Hanoi release with Chrome and local data only."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:18080")
    parser.add_argument("--channel", default="chrome")
    parser.add_argument("--screens", type=Path)
    args = parser.parse_args()
    origin = urlsplit(args.url)
    assert origin.hostname in ("localhost", "127.0.0.1")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, service_workers="block")
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route(
            "**/*", lambda r: r.continue_() if urlsplit(r.request.url).netloc == origin.netloc else r.abort()
        )
        page.goto(args.url + "/studio#demand")
        page.set_default_timeout(8000)
        loc = page.locator
        loc("#coffee-ward").select_option("00166")
        expect(loc("#cr-peers")).to_contain_text("20,63")
        expect(loc("#cr-test")).to_contain_text("145")
        expect(loc("#cr-test")).to_contain_text("177")
        expect(loc("#cr-quality")).to_contain_text("124/126")
        expect(loc("#cr-reviews a")).to_have_count(6)
        expect(loc("#cr-receipts article")).to_have_count(3)
        expect(loc("#cr-basket-result")).to_contain_text("74.000 đ")
        loc("#cr-basket").select_option("2")
        expect(loc("#cr-basket-result")).to_contain_text("thấp hơn")
        expect(loc("#cr-delivery > p a")).to_have_count(2)
        expect(loc("#cr-sales .cr-sale")).to_have_count(85)
        loc("#cr-sales-category").select_option("Cà phê")
        expect(loc("#cr-sales .cr-sale")).to_have_count(30)
        loc("#cr-sales-venue").select_option(label="Cà Phê Muối Chú Long - Đường Láng")
        expect(loc("#cr-sales .cr-sale")).to_have_count(4)
        expect(loc("#cr-sales .cr-sold").first).to_contain_text("999+")
        loc("#cr-sales-category").select_option("Trà sữa")
        expect(loc("#cr-sales")).to_contain_text("Không có món phù hợp")
        loc("#cr-sales-venue").select_option("")
        loc("#cr-sales-category").select_option("")
        expect(loc("#cr-local")).to_contain_text("đoạn ngõ/ngách", timeout=20000)
        expect(loc("#cr-local")).not_to_contain_text("Chưa đủ dữ liệu")
        expect(loc("#cr-chains article")).to_have_count(4)
        expect(loc("#cr-ranking article.current")).to_have_count(1)
        loc("#cr-weight").select_option("75")
        expect(loc("#cr-ranking article.current")).to_have_count(1)
        loc("#cr-weight").select_option("55")
        if args.screens:
            loc("#cr-root").evaluate("el=>el.scrollIntoView({block:'start'})")
            page.wait_for_timeout(500)
            page.screenshot(path=args.screens / "research.png")
        loc("#cr-persona").select_option("education")
        expect(loc("#cr-profile")).to_contain_text("buổi học")
        loc("#cr-drink").select_option("bac_xiu")
        expect(loc("#cr-offer")).to_contain_text("0/2")
        expect(loc("#cr-offer")).to_contain_text("4.000 đ")
        loc("#cr-budget").press("End")
        expect(loc("#cr-offer")).to_contain_text("2/2")
        expect(loc("#cr-offer")).to_contain_text("100.000")
        loc("#cr-persona").select_option("transit")
        expect(loc("#cr-profile")).to_contain_text("đổi tuyến")
        loc("#coffee-ward").select_option("09661")
        expect(loc("#cr-peers")).to_contain_text("Chưa đủ quan sát")
        expect(loc("#cr-local")).to_contain_text("09661", timeout=20000)
        expect(loc("#cr-ranking article.current")).to_have_count(0)
        page.set_viewport_size({"width": 390, "height": 844})
        assert loc("#cr-root").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        page.set_viewport_size({"width": 1440, "height": 900})
        loc('[data-tab="expansion"]').click()
        c = page.request.get(args.url + "/api/v1/expansion/summary", max_redirects=0).json()["coverage"]

        def fmt(n):
            return f"{n:,}".replace(",", ".")

        assert c["display"] > 10000 and c["improved"] > 0
        expect(loc("#company-quality")).to_contain_text(fmt(c["active"] - c["display"]))
        expect(loc("#company-quality")).to_contain_text(fmt(c["quality"]["numbered_positions"]) + " vị trí")
        loc("#coverage-actions").get_by_text("Đã duyệt hoặc khớp địa chỉ", exact=True).click()
        expect(loc("#market-status")).to_contain_text(fmt(c["quality"]["numbered"]) + " kết quả")
        loc("#coverage-actions").get_by_text("Đã nâng cấp", exact=True).click()
        expect(loc("#market-status")).to_contain_text(fmt(c["improved"]) + " kết quả")
        if args.screens:
            loc("#coverage-card").evaluate("el=>el.scrollIntoView({block:'start'})")
            page.wait_for_timeout(500)
            page.screenshot(path=args.screens / "quality.png")
        loc("#coverage-actions").get_by_text("Đã duyệt", exact=True).click()
        expect(loc("#market-status")).to_have_text("51 kết quả · 51 có tọa độ · Đã duyệt tọa độ")
        assert not errors, errors
        browser.close()
        print("Customer research and approved-only directory passed.")


if __name__ == "__main__":
    main()
