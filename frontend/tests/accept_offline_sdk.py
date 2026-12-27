"""Exercise the actual submission at localhost without external map traffic."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def verify(origin: str, channel: str | None, shots: Path | None) -> None:
    if urlsplit(origin).hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Local deployment only")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=channel, args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]
        )
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, service_workers="block")
            page.set_default_timeout(60000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))

            def guard(route):
                if route.request.url.startswith(origin + "/"):
                    route.continue_()
                else:
                    errors.append("External: " + str(urlsplit(route.request.url).hostname))
                    route.abort()

            page.route("**/*", guard)
            page.add_init_script("""let lib;
            Object.defineProperty(window,'wemapgl',{configurable:true,get(){return lib},set(obj){
              lib=obj; const Real=obj.Map;obj.Map=class extends Real{
                constructor(opts){super(opts);window.sdkMap=this;}
              }
            }});""")

            def capture(name):
                if shots:
                    shots.mkdir(exist_ok=True, parents=True)
                    page.wait_for_timeout(550)
                    page.screenshot(path=shots / (name + ".png"))

<<<<<<< HEAD
=======
            page.goto(origin + "/")
            page.wait_for_function(
                "()=>document.querySelector('#market-enabled').checked && document.querySelector('#market-layer').value==='coverage' && document.querySelector('#market-pins button')"
            )
            assert not page.locator("#company-layers input[type=checkbox]:checked").count()
            page.select_option("#supply-points", "alleys")
            page.wait_for_function("""() => {
              const m=window.sdkMap;
              if(!m.getLayer('research') || !m.loaded())return false;
              for(const f of m.queryRenderedFeatures({layers:['research']})){
                const point=m.project(f.geometry.coordinates);
                if(!m.queryRenderedFeatures(point,{layers:['areas-fill']}).length)continue;
                m.fire('click',{point,lngLat:m.unproject(point),originalEvent:new MouseEvent('click')});
                return true;
              }
              return false;
            }""")
            page.wait_for_timeout(400)
            note = page.locator("#supply-note").inner_text()
            assert "điểm trong cụm" in note or "hồ sơ theo ngõ" in note, note
>>>>>>> origin/main
            page.goto(origin + "/?companies=all")
            assert page.evaluate("APP_CONFIG.offlineSdk && !APP_CONFIG.wemapToken")
            assert page.input_value("#map-engine") == "offline"
            assert page.locator("#map-engine option[value=online]").is_disabled()
            assert page.locator("script[src*='wemap-gl.js']").get_attribute("src").startswith("/static/")
            page.wait_for_function(
                "()=>window.sdkMap?.getLayer('company-clusters')"
                " && sdkMap.getSource('company-points').serialize().data.features.length===4214"
                " && sdkMap.queryRenderedFeatures({layers:['company-clusters']}).length>0"
            )
            print("SDK: 4214 positions", flush=True)
            capture("firms")
            assert page.locator("#area-level option").count() == 3
            page.select_option("#area-level", "quoc_gia")
            page.select_option("#area-level", "tinh")
            page.evaluate("document.querySelectorAll('details.group').forEach(d=>d.open=true)")
            page.check("#roads-enabled")
            page.select_option("#roads-mode", "alley")
            page.select_option("#company-ward", "00166")
            assert page.input_value("#area-level") == "xa_phuong"
            page.wait_for_function(
                "()=>sdkMap.getLayer('hanoi-streets') && sdkMap.queryRenderedFeatures({layers:['hanoi-streets']}).some(f=>f.properties.alley)"
            )
            print("SDK:", page.inner_text("#roads-status"), flush=True)
            capture("streets")
            assert (
                page.evaluate(
                    """async()=> (await (await fetch('/api/v1/pois?limit=1&hanoi_only=true')).json()).total"""
                )
                == 14723
            )
            page.check("input[name=cat][value=cafe]")
            page.wait_for_function(
                "()=>sdkMap.queryRenderedFeatures({layers:['pois-circle','pois-clusters']}).length>0"
            )
            assert page.is_enabled("#draw-start")
            info = page.request.get(origin + "/api/v1/expansion/summary", max_redirects=0).json()
            c = info["coverage"]
            assert c["display"] > 10000 and c["verified"] == 51 and c["improved"] > 0
            counts = {v["key"]: v["total"] for v in c["views"]}
            counts["outlets"] = info["outlets"]["total"]
            ward = next(w for w in c["wards"] if w["code"] == "00166")

            def fmt(n):
                return f"{n:,}".replace(",", ".")

            for key in ("coverage", "proximity", "approved", "numbered", "improved", "outlets"):
                page.goto(origin + "/?companies=off&layer=" + key)
                page.wait_for_function(
                    "()=>window.sdkMap?.getLayer('areas-fill') && document.querySelector('#market-pins button')"
                )
                page.wait_for_timeout(1600)
                print(key, page.text_content("#market-status"), flush=True)

                page.wait_for_function(
                    "n=>document.querySelector('#market-status').textContent.includes(n+' bản ghi')",
                    arg=fmt(counts[key]),
                )
                if key == "approved":
                    assert page.locator("#coverage-hint").evaluate("el=>el.hidden")
                capture(key)
            page.select_option("#map-engine", "local")
            page.wait_for_selector("#local-areas path", state="attached")
            assert "layer=outlets" in page.url
            page.select_option("#map-engine", "offline")
            page.wait_for_function(
                "()=>window.sdkMap?.getLayer('areas-fill') && document.querySelector('#market-pins button')"
            )
            page.goto(origin + "/?map=offline&companies=off&layer=coverage&ward=00166")
            page.wait_for_function(
                "n=>document.querySelector('#market-status').textContent.includes(n+' bản ghi')",
                arg=fmt(ward["before"] + ward["added"]),
            )
            page.wait_for_function("()=>window.sdkMap?.getZoom()>11")
            assert not errors, errors
            print("Offline SDK, SVG, POI, roads, controls and expanded layers OK; no external requests.")
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin", default="http://127.0.0.1:18080")
    parser.add_argument("--channel")
    parser.add_argument("--shots", type=Path)
    args = parser.parse_args()
    verify(args.origin.rstrip("/"), args.channel, args.shots)
