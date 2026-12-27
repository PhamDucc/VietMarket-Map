"""Run against a local Hanoi deployment without loading any remote SDK or tiles."""

import argparse
from urllib.parse import urlsplit

from playwright.sync_api import Page, Route, sync_playwright


def vn(n: int) -> str:
    """7892 -> '7.892', như dòng trạng thái trên trang."""
    return f"{n:,}".replace(",", ".")


def accept(page: Page, url: str) -> None:
    if urlsplit(url).hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Use a local Hanoi deployment")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def limit(route: Route) -> None:
        if route.request.url.startswith(url + "/") and "wemap" not in route.request.url.lower():
            route.continue_()
        else:
            if route.request.resource_type in ("fetch", "xhr"):
                errors.append("Unexpected API request")
            route.abort()

    page.route("**/*", limit)
    page.set_default_timeout(30000)
    page.goto(url + "/?companies=all")
    assert page.locator("#company-status").count()
    # Các nhóm lớp gập được: mở hết để thao tác như người dùng đã mở nhóm
    page.evaluate("document.querySelectorAll('details.group').forEach(d => { d.open = true })")

    def data(path: str):
        return page.evaluate("p=>fetch('/api/v1/companies/'+p).then(r=>r.json())", path)

    actual = data("references/coverage")["summary"]
    page.wait_for_function(
        """n => document.querySelectorAll('#local-dots circle:not(.sample)').length === n
        && document.querySelectorAll('#local-areas path').length === 126""",
        arg=actual["positions"],
    )
    assert f"{vn(actual['point_sites'])} hồ sơ có điểm" in page.locator("#company-status").inner_text()
    poi = page.locator("input[name=cat]").first
    page.route("**/api/v1/pois?*", lambda route: route.fulfill(status=503, body="offline"))
    poi.check()
    page.locator("#poi-error").wait_for(state="visible")
    assert page.locator("#local-dots circle:not(.sample)").count() == actual["positions"]
    poi.uncheck()
    page.unroute("**/api/v1/pois?*")
    poi.check()
    page.locator("#poi-error").wait_for(state="hidden")
    assert page.locator("#local-pois path").first.get_attribute("d")
    poi.uncheck()
    for level, size in (("tinh", 34), ("quoc_gia", 1), ("xa_phuong", 126)):
        page.select_option("#area-level", level)
        assert page.locator("#local-areas path").count() == size
    page.locator("#local-dots circle.shared").last.dispatch_event("click")
    assert page.locator("#local-popup p").count() >= 2
    page.click("#company-clear")
    assert not page.locator("#local-popup").is_visible()
    assert not page.locator("#local-dots circle").count()

    count = data("map/coverage?include_extended=true")["summary"]["address_sites"]
    one = data("map?limit=1")["features"][0]["properties"]["site_id"]
    entrances = data("guides/coverage?tier=G")["distinct_sites"]
    total = data("guides/coverage?tier=F&tier=G&tier=Q&include_recovered=true")["distinct_sites"]
    assert total >= entrances > 0 and count > 0
    page.evaluate("""() => {
   const events={},sources={},layers={};
   const map={on:(e,...args)=>events[e]=args.at(-1),isStyleLoaded:()=>true,
     addSource:(id,s)=>sources[id]={data:s.data,setData(data){this.data=data}},getSource:id=>sources[id],
     addLayer:l=>layers[l.id]=l,getLayer:id=>layers[id]};
   class Popup {
     setLngLat(){return this}
     setDOMContent(el){window.message=el.textContent;return this}
     addTo(){return this} remove(){}
   }
   window.demo={events,sources,layers};
   window.installCompanyLayers(map,{Popup},()=>false);
 }""")

    def enable(t):
        page.check('#company-layers input[value="' + t + '"]')

    def expect(add, nav):
        page.wait_for_function(
            "() => document.getElementById('company-status').textContent.startsWith('"
            + vn(add)
            + " hồ sơ có điểm địa chỉ · "
            + vn(nav)
            + " hồ sơ có chỉ dẫn')"
        )
        print(page.locator("#company-status").text_content(), flush=True)

    enable("G")
    expect(0, entrances)
    enable("F")
    expect(0, entrances)
    assert page.evaluate("demo.sources['company-lines'].data.features.length") > 0
    enable("Q")
    enable("restored")
    expect(0, total)
    enable("VAB")
    enable("CIE")
    expect(count, total)
    page.evaluate("""() => {
   demo.events["style.load"]()
   const features=demo.sources["company-points"].data.features;
   demo.events.click({features:[features.find(f=>f.properties.count>1)]});
 }""")
    assert page.evaluate("window.message.length>10")
    page.fill("#company-query", one)
    expect(1, 0)
    assert page.evaluate("demo.sources['company-points'].data.features.length===1")
    page.fill("#company-query", "")
    expect(count, total)
    page.locator("#company-records summary").click()
    assert page.locator("#company-list p").count() == 20
    page.click("#company-list button")
    assert page.locator("#company-list p").count() == 40
    coverage = data("references/coverage")
    summary = coverage["summary"]
    page.click("#company-city")
    expect(count, total)
    text = page.locator("#company-status").text_content()
    assert f"{vn(summary['point_sites'])} hồ sơ có điểm tại {summary['point_wards']}" in text
    assert f"{summary['represented_wards']} địa bàn" in text
    assert page.locator("#company-ward option").count() == 127
    assert page.evaluate("demo.sources['company-segments'].data.features.length") > 0
    assert (
        page.evaluate("demo.sources['company-points'].data.features.filter(f=>!f.properties.area).length")
        == summary["positions"]
    )
    assert summary["point_wards"] == 126
    assert summary["point_sites"] == count + total + summary["reference_sites"]
    assert len({w["ward"] for w in coverage["wards"] if w["point_sites"]}) == 126
    sample = next(w for w in coverage["wards"] if w["samples"])
    page.select_option("#company-ward", sample["ward"])
    expect(sample["address_sites"], sample["guide_sites"])
    assert page.evaluate("demo.sources['company-points'].data.features.length") == sample["positions"]
    page.click("#company-samples summary")
    assert sample["samples"][0]["name"] in page.locator("#company-samples").text_content()
    page.fill("#company-query", sample["samples"][0]["site_id"])
    page.wait_for_function("() => demo.sources['company-points'].data.features.length === 0")
    assert sample["samples"][0]["name"] in page.locator("#company-samples").text_content()
    page.fill("#company-query", "")
    page.select_option("#company-ward", "")
    expect(count, total)
    for value in ("NZL", "T"):
        page.uncheck(f'#company-layers input[value="{value}"]')
    expect(count, total)
    assert page.evaluate("demo.sources['company-segments'].data.features.length") == 0
    page.click("#company-clear")
    assert page.evaluate("demo.sources['company-points'].data.features.length") == 0
    assert not errors, errors
    print("Map adapter, search, toggles, popup, style reload, paging ok")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://localhost:8080")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            accept(browser.new_page(service_workers="block"), args.url.rstrip("/"))
        finally:
            browser.close()
