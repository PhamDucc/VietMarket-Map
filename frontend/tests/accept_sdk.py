"""Exercise real WeMap GL JS with a local style and no external traffic."""

import argparse
import base64
import hashlib
import tarfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import Route, sync_playwright

from app.config import Settings, get_settings
from app.main import app


def check(archive: Path, origin: str, channel: str | None) -> None:
    if urlsplit(origin).hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Local deployment required")
    fake = Settings(_env_file=None, wemap_access_token="offline-sdk-test")
    app.dependency_overrides[get_settings] = lambda: fake
    try:
        with TestClient(app, base_url=origin) as client:
            html = client.get("/?companies=all").text
            fallback = {
                code: client.get(f"/?companies=all&map=local&reason={code}").text
                for code in ("401", "403", "429", "network", "sdk")
            }
    finally:
        app.dependency_overrides.pop(get_settings, None)
    assets = {}
    with tarfile.open(archive) as src:
        for ext in ("css", "js"):
            name = "dist/wemap-gl." + ext
            stream = src.extractfile("package/" + name)
            assert stream is not None
            asset = stream.read()
            assert "sha384-" + base64.b64encode(hashlib.sha384(asset).digest()).decode() in html
            assets["https://unpkg.com/wemap-gl-js@0.0.4/" + name] = asset
    styles = []
    errors = []
    failure = ""
    cors = {"Access-Control-Allow-Origin": "*"}

    def route(r: Route) -> None:
        url = r.request.url
        parts = urlsplit(url)
        if url == origin + "/?companies=all":
            r.fulfill(body=html, content_type="text/html; charset=utf-8")
        elif url.startswith(origin + "/?map=local"):
            params = parse_qs(parts.query)
            reason = params.get("reason", [""])[0]
            if reason not in fallback or params.get("companies") != ["all"]:
                errors.append("Invalid recovery URL")
                r.abort()
                return
            r.fulfill(body=fallback[reason], content_type="text/html; charset=utf-8")
        elif url.startswith((origin + "/static/", origin + "/api/v1/")) or (
            r.request.method == "GET"
            and url.startswith(origin + "/ui/regions/")
            and parts.path.endswith("/profile")
        ):
            # Local HTMX fetches the selected ward while the SDK redraws its layers.
            r.continue_()
        elif url in assets:
            if failure == "sdk" and url.endswith(".js"):
                r.abort()
                return
            mime = "application/javascript" if url.endswith(".js") else "text/css"
            r.fulfill(body=assets[url], content_type=mime, headers=cors)
        elif parts.hostname == "apis.wemap.asia" and (
            parts.path == "/" or parts.path.endswith("/style.json")
        ):
            styles.append(parts.path)
            if failure:
                if failure == "network":
                    r.abort()
                elif failure == "cors":
                    # A browser cannot expose an HTML denial without a matching CORS header.
                    r.fulfill(
                        status=403,
                        headers={"Access-Control-Allow-Origin": "https://other.invalid"},
                        content_type="text/html",
                        body="<html>Access denied</html>",
                    )
                else:
                    r.fulfill(status=int(failure), body="denied", headers=cors)
                return
            layer = {"id": "background", "type": "background"}
            r.fulfill(json={"version": 8, "sources": {}, "layers": [layer]}, headers=cors)
        else:
            if parts.hostname and parts.hostname.endswith("wemap.asia"):
                errors.append(parts.path)
            r.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=channel, args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]
        )
        try:
            page = browser.new_page(service_workers="block")
            page.route("**/*", route)
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.add_init_script("""let sdk;
              Object.defineProperty(window,'wemapgl',{get(){return sdk},set(obj){
                sdk=obj; const Native=obj.Map;
                obj.Map=class extends Native{constructor(opts){super(opts);window.realMap=this;}}
              }});""")
            page.goto(origin + "/?companies=all")
            actual = page.evaluate("""async ()=>(await (await fetch(
              '/api/v1/companies/references/coverage')).json()).summary""")
            assert actual["positions"] > 0
            rendered = """n=> window.realMap?.getLayer('company-points') &&
              realMap.getSource('company-points').serialize().data.features.length===n &&
              realMap.queryRenderedFeatures({layers:['company-clusters']}).length>0"""
            page.wait_for_function(rendered, arg=actual["positions"])
            assert len(styles) == 1
            # Trigger an immediate redraw before the replacement style can arrive.
            page.evaluate("""()=>{
                const style=document.querySelector('#wemap-style');
                style.value='osm-liberty';
                style.dispatchEvent(new Event('change'));
                document.querySelector('#company-ward').dispatchEvent(new Event('change'));
            }""")
            page.wait_for_function("()=>document.querySelector('#sdk-status').textContent.includes('Đã nạp')")
            page.wait_for_function(rendered, arg=actual["positions"])
            assert len(styles) == 2 and not errors, errors
            print("WeMap GL rendered", actual["positions"], "points before and after style change")
            page.evaluate("document.querySelectorAll('details.group').forEach(d => { d.open = true })")
            page.check("#roads-enabled")
            page.select_option("#roads-mode", "alley")
            page.select_option("#area-level", "tinh")
            page.select_option("#company-ward", "00166")
            assert page.input_value("#area-level") == "xa_phuong"
            alleys = """()=>realMap.getLayer('hanoi-streets') &&
              realMap.queryRenderedFeatures({layers:['hanoi-streets']}).some(f=>f.properties.alley)"""
            page.wait_for_function(alleys)
            print("WeMap GL alleys", page.inner_text("#roads-status"))
            page.select_option("#wemap-style", index=0)
            page.wait_for_function("()=>document.querySelector('#sdk-status').textContent.includes('Đã nạp')")
            page.wait_for_function(alleys)
            assert len(styles) == 3 and not errors, errors
            for failure in ("403", "cors", "401", "429", "network", "sdk"):
                styles.clear()
                page.goto(origin + "/?companies=all", wait_until="commit")
                page.wait_for_selector("#fallback-status")
                page.wait_for_selector("#local-dots circle", state="attached")
                reason = parse_qs(urlsplit(page.url).query)["reason"][0]
                # Some browser/test combinations expose the status even for a blocked origin.
                assert reason in ({"network", "403"} if failure == "cors" else {failure}), page.url
                assert "Access denied" not in page.content()
                assert page.evaluate("window.APP_CONFIG.wemapToken === ''")
                assert f"{actual['point_sites']:,}".replace(",", ".") in page.text_content("#company-status")
                if failure in {"403", "cors"}:
                    page.evaluate(
                        "document.querySelectorAll('details.group').forEach(d => { d.open = true })"
                    )
                    page.check("#roads-enabled")
                    page.select_option("#roads-mode", "alley")
                    page.select_option("#company-ward", "00166")
                    page.wait_for_selector("#local-roads path.alley", state="attached")
                assert len(styles) == (0 if failure == "sdk" else 1) and not errors, errors
                print("Local recovery", failure, "OK · style requests", len(styles), "reason", reason)
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--origin", default="http://127.0.0.1:8080")
    parser.add_argument("--channel")
    opts = parser.parse_args()
    check(opts.archive, opts.origin.rstrip("/"), opts.channel)
