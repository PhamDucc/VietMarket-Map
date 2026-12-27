"""Exercise linked research views against a local Hanoi snapshot, without any external calls."""

import argparse
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(origin: str, channel: str):
    if urlsplit(origin).hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Local deployment only")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=channel, args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]
        )
        page = browser.new_page(viewport={"width": 1440, "height": 960}, service_workers="block")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
        page.set_default_timeout(45000)
        expect.set_options(timeout=30000)
        summary = page.request.get(origin + "/api/v1/expansion/summary", max_redirects=0).json()
        coverage = summary["coverage"]
        assert coverage["display"] >= 10329 and coverage["verified"] == 51
        total = f"{coverage['display']:,}".replace(",", ".")
        positions = f"{coverage['positions']:,}".replace(",", ".")
        loc = page.locator
        page.goto(origin + "/studio?ward=00004&supply=merged#demand")
        expect(loc("#insight")).to_contain_text("322 điểm")
        expect(loc("#ward")).to_have_value("00004")
        loc("#market-source").select_option("strict")
        expect(loc("#insight")).to_contain_text("175 điểm")
        loc('[data-tab="overview"]').click()
        expect(loc("#summary")).to_contain_text("5.249")
        loc("#source-check summary").click()
        expect(loc("#source-info")).to_contain_text(total)
        expect(loc("#secondary tbody tr")).to_have_count(71)
        expect(loc("#gaps tbody tr")).to_have_count(126)
        loc('[data-tab="sites"]').click()
        loc("#compare button.primary").first.click()
        expect(loc("#siteResult tbody tr")).to_have_count(2)
        expect(loc("#decision")).to_contain_text("Lọc nghi trùng")
        page.goto(origin + "/studio?firm=ASEM-21534#review")
        expect(loc("#industry-summary")).to_contain_text(total + " hồ sơ có mốc")
        expect(loc("#industry-summary")).to_contain_text(positions + " vị trí")
        expect(loc("#firms tbody tr")).to_have_count(1)
        loc("#firms a").first.click()
        expect(loc("#market-detail")).to_contain_text("ASEM-21534")
        print("Ward, source, industry, reports and location link OK", flush=True)
        page.goto(origin + "/")
        expect(loc("#market-status")).to_contain_text(total)
        loc("#market-source").select_option("merged")
        loc("#supply-points").select_option("cafe")
        expect(loc("#supply-note")).to_contain_text("7.601")
        loc("#supply-points").select_option("alleys")
        expect(loc("#supply-note")).to_contain_text("1.109")
        loc("#supply-points").select_option("")
        loc("#search").fill("Phố Huế")
        expect(loc('#search-results [data-place="road"]').first).to_be_attached()
        loc("#search").fill("Ba Đình")
        loc("#search-results [data-select-area='00004']").click()
        expect(loc("#map-insight")).to_contain_text("322 điểm")
        loc('label[for="tab-site"]').first.click()
        loc("#site-recs-form button").click()
        expect(loc("#site-recs")).to_contain_text("hợp nhất")
        loc("#site-recs [data-use=a]").first.click()
        expect(loc("#rings")).to_contain_text("800 m")
        loc("#site-zones-form button").click()
        expect(loc("#site-zones")).to_contain_text("hợp nhất")
        page.evaluate("""sessionStorage.setItem("vmm.draft",JSON.stringify({
          name:"Test",market_source:"strict",market:{enabled:true,layer:"improved",ward:"00004"}
        }))""")
        page.goto(origin + "/")
        expect(loc("#market-source")).to_have_value("strict")
        expect(loc("#market-layer")).to_have_value("improved")
        expect(loc("#market-filters [name=ward]")).to_have_value("00004")
        expect(loc("#market-enabled")).to_be_checked()
        assert not errors, errors
        print("Offline map, search, recommendations and network catchments OK")
        browser.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--origin", default="http://127.0.0.1:18080")
    cli.add_argument("--channel", default="chrome")
    args = cli.parse_args()
    run(args.origin, args.channel)
