"""Route của frontend với backend giả (httpx.MockTransport): không cần mạng hay database."""

import json
import re
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.account import client_ip
from app.api_client import BackendClient, BackendError, get_api
from app.config import Settings, get_settings
from app.main import app
from app.routes import PUBLIC_DATA, READ_ROUTES

META = {
    "n_areas": 1,
    "n_pois": 0,
    "n_population": 0,
    "has_demo": True,
    "sources": [],
    "weights": {"size": 30, "access": 25, "demand": 25, "competition": 20},
    "weight_labels": {
        "size": "Quy mô",
        "access": "Tiếp cận",
        "demand": "Nhu cầu",
        "competition": "Cạnh tranh",
    },
    "weight_short_labels": {"size": "QM", "access": "TC", "demand": "NC", "competition": "CT"},
    "unused_weights": ["demand"],
    "max_compare": 2,
}
ROW = {
    "geo_code": "X",
    "name": "Khu X",
    "score": 50.0,
    "rank": 1,
    "rank_default": 1,
    "rank_change": 0,
    "confidence": 0.5,
    "confidence_label": "trung bình",
    "eligible": True,
    "status": "ahead",
    "recommendation": "Cần khảo sát",
    "reason": "Mạnh nhất: đông dân.",
    "contributions": {},
    "base": 0.0,
    "missing": [],
    "flags": [],
    "raw": {"size": 1000, "access": 2.0, "competition": None},
}

UNKNOWN = ROW | {
    "geo_code": "Z",
    "name": "Khu Z",
    "eligible": False,
    "score": 0.0,
    "rank": 0,
    "status": "unknown",
}
UNKNOWN |= {"recommendation": "Chưa đủ dữ liệu để kết luận", "reason": "Lý do: chưa có dân số."}


def fake_backend(request: httpx.Request) -> httpx.Response:
    path = request.url.path.removeprefix("/api/v1")
    if path == "/meta":
        return httpx.Response(200, json=META)
    if path == "/search/places":
        return httpx.Response(
            200, json={"query": request.url.params["q"], "results": [], "message": "Không có"}
        )
    if path == "/regions/KHONG-CO/profile":
        return httpx.Response(404, json={"detail": "Không tìm thấy địa bàn"})
    if path == "/scoring/rank":
        body = json.loads(request.content)
        weights = {**META["weights"], **body["weights"]}
        return httpx.Response(
            200,
            json={
                "weights": weights,
                "shares": {k: weights[k] for k in ("size", "access", "competition")},
                "summary": {"threshold": 60, "ahead": 1, "below": 0, "unknown": 1},
                "labels": META["weight_labels"],
                "short_labels": META["weight_short_labels"],
                "max_compare": META["max_compare"],
                "disclaimer": "thử nghiệm",
                "results": [ROW, UNKNOWN],
                "stability": {
                    "eligible": 1,
                    "stable_count": 1,
                    "top_k": 1,
                    "scenarios": [{"weights": {"size": 30}}],
                    "rows": [dict(ROW, top_hits=1, best=1, worst=1)],
                },
            },
        )
    if path == "/survey/count":
        return httpx.Response(422, json={"detail": "bad"})
    if path == "/regions":
        return httpx.Response(200, json={"type": "FeatureCollection", "features": []})
    return httpx.Response(500)


def down_backend(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("refused", request=request)


def _client(handler) -> Iterator[TestClient]:
    api = BackendClient("http://backend", transport=httpx.MockTransport(handler))
    app.dependency_overrides[get_api] = lambda: api
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield from _client(fake_backend)


def test_market_expansion_proxy_and_filters(client):
    for url in ("/?map=local", "/studio"):
        html = client.get(url).text
        assert 'id="market-filters"' in html and "expansion.js" in html
    assert client.get("/api/v1/expansion/private").status_code == 404


def test_market_expansion_read_only_routes():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"path": request.url.path, "ward": request.url.params.get("ward")})

    for c in _client(handler):
        response = c.get("/api/v1/expansion?ward=00166")
        assert response.json() == {"path": "/api/v1/expansion", "ward": "00166"}
        assert c.get("/api/v1/expansion/summary").json()["path"] == "/api/v1/expansion/summary"
        assert c.get("/api/v1/expansion/facets?layer=food").json()["path"] == "/api/v1/expansion/facets"
        assert c.post("/api/v1/expansion", json={}).status_code in (404, 405)


def test_single_source_layer_states_its_date(client, monkeypatch):
    assert "Nguồn duy nhất: OpenStreetMap." in client.get("/?map=local").text
    monkeypatch.setitem(META, "poi_from", "2026-12-24")
    monkeypatch.setitem(META, "poi_to", "2026-12-24")
    assert "chụp ngày 24/12/2026." in client.get("/?map=local").text
    monkeypatch.setitem(META, "poi_from", "2026-11-01")
    assert "chụp ngày 01/11/2026 – 24/12/2026." in client.get("/?map=local").text


@pytest.fixture
def down() -> Iterator[TestClient]:
    yield from _client(down_backend)


def test_index_uses_meta_from_backend(client):
    html = client.get("/").text
    assert "DỮ LIỆU DEMO" in html
    assert 'title="Quy mô"' in html and "<span>QM</span>" in html
    assert "Chưa có token WeMap" in html and "wemap-gl.js" not in html


def test_two_pages_share_navigation_and_styles(client):
    """Hai trang dùng chung thanh điều hướng, token; Studio không nạp HTMX, và không có khóa thì không nhắc tới SDK WeMap."""
    index, studio = client.get("/").text, client.get("/studio").text
    for html in (index, studio):
        assert 'class="topbar"' in html and "css/app.css" in html
        assert html.count('aria-current="page"') == 1
    assert '<a href="/" aria-current="page">' in index
    assert '<a href="/studio" aria-current="page">' in studio
    assert "htmx" not in studio and "wemap-gl" not in studio


def test_studio_site_map_follows_the_wemap_key(client, monkeypatch):
    page = client.get("/studio").text
    assert '"mode": "none"' in page and "Chưa có khóa WeMap" in page
    opts = Settings(_env_file=None, wemap_access_token="online-test-only")
    app.dependency_overrides[get_settings] = lambda: opts
    r = client.get("/studio")
    assert '"mode": "online"' in r.text and "online-test-only" in r.text and "sha384-" in r.text
    assert "no-store" in r.headers["cache-control"]
    assert '<script src="https://unpkg.com/wemap' not in r.text  # chỉ nạp khi mở tab Mặt bằng
    monkeypatch.setattr("app.routes.offline_ready", lambda: True)
    opts = Settings(_env_file=None, wemap_access_token="online-test-only", offline_sdk=True)
    page = client.get("/studio").text
    assert '"mode": "offline"' in page and "online-test-only" not in page and "unpkg.com/wemap" not in page


def test_index_when_backend_down_still_renders(down):
    r = down.get("/")
    assert r.status_code == 200
    assert "Không kết nối được backend" in r.text


def test_offline_sdk_does_not_expose_online_key(client, monkeypatch):
    monkeypatch.setattr("app.routes.offline_ready", lambda: True)
    opts = Settings(_env_file=None, wemap_access_token="online-test-only", offline_sdk=True)
    app.dependency_overrides[get_settings] = lambda: opts
    page = client.get("/")
    assert "online-test-only" not in page.text
    assert "connect-src 'self'" in page.headers["content-security-policy"]
    assert "/static/vendor/wemap-gl-js@0.0.4/wemap-gl.js" in page.text
    assert "local-map.js" not in page.text
    assert "map=offline&amp;companies=off&amp;layer=coverage" in client.get("/studio").text
    assert "online-test-only" in client.get("/?map=online").text
    assert "local-map.js" in client.get("/?map=local").text
    monkeypatch.setattr("app.routes.offline_ready", lambda: False)
    assert "online-test-only" not in client.get("/").text
    assert "online-test-only" not in client.get("/?map=offline").text


def test_wemap_configuration_isolated_from_local_mode(client):
    opts = Settings(_env_file=None, wemap_access_token="  offline-test-only  ")
    app.dependency_overrides[get_settings] = lambda: opts
    page = client.get("/?companies=off&ignored=sensitive-param")
    assert "no-store" in page.headers["cache-control"]
    assert 'href="/?map=local&amp;companies=off"' in page.text
    assert "sensitive-param" not in page.text and '"offline-test-only"' in page.text
    assert "wemap-gl.js" in page.text
    local = client.get("/?map=local&companies=off&reason=403").text
    assert "offline-test-only" not in local and "wemap-gl" not in local
    assert "local-map.js" in local and "Chưa có token" not in local and "(403)" in local
    assert "untrusted-value" not in client.get("/?map=local&reason=untrusted-value").text
    opts.wemap_access_token = "    "
    assert "wemap-gl" not in client.get("/").text


def test_htmx_partial_when_backend_down_shows_error(down):
    r = down.get("/ui/search", params={"q": "a"}, headers={"HX-Request": "true"})
    assert r.status_code == 200 and "Không kết nối được backend" in r.text
    assert down.get("/ui/search", params={"q": "a"}).status_code == 502


def test_empty_search_does_not_call_backend(down):
    assert down.get("/ui/search", params={"q": "  "}).text.strip() == ""


def test_profile_404(client):
    assert client.get("/ui/regions/KHONG-CO/profile").status_code == 404


def test_ranking_sends_weights_and_limits_pins(client):
    html = client.post("/ui/ranking", data={"competition": 0, "pin": ["X", "Y", "Z"]}).text
    assert "CT <b>0%</b>" in html and "QM <b>30%</b>" in html and "NC <b>" not in html
    assert "tối đa 2" in html
    assert 'id="rank-stability"' in html and "1/1" in html and "1–1" in html


def test_survey_count_invalid(client):
    assert "không hợp lệ" in client.post("/ui/survey-count", data={"polygon": "khong-phai-json"}).text
    assert "không hợp lệ" in client.post("/ui/survey-count", data={"polygon": "{}"}).text


def test_api_proxy(client):
    r = client.get("/api/v1/regions", params={"level": "xa_phuong"})
    assert r.status_code == 200 and r.json()["type"] == "FeatureCollection"


SITE = {
    "rank": 1,
    "road": "<b>Phố X</b>",
    "score": 65.386,
    "lng": 105.8,
    "lat": 21.03,
    "evidence": {
        "factors": [{"label": "Dân số", "value": 13799, "unit": "người", "points": 40.0}],
        "limits": ["Chưa đo doanh thu."],
    },
}
RECS = {
    "name": "Phường X",
    "eligible_count": 76,
    "status": "ok",
    "top_tie": True,
    "results": [SITE],
    "sensitivity": None,
    "note": "Ghi chú.",
    "attribution": "© OSM",
}
POLYGON = {"type": "Polygon", "coordinates": [[[105.8, 21], [105.9, 21], [105.9, 21.1], [105.8, 21]]]}
BAND = {"geometry": POLYGON, "area_km2": 0.29, "population_estimate": None, "counts": {}}
ZONES = {
    "mode": "walk",
    "direction": "inbound",
    "bands": [{**BAND, "minutes": 5}, {**BAND, "minutes": 10}],
    "note": "",
    "attribution": "© OSM",
}
ROUTE = {
    "source": "osm_offline",
    "mode": "walk",
    "distance_m": 670.0,
    "duration_s": 482.4,
    "geometry": {"type": "LineString", "coordinates": [[105.8, 21.03], [105.79, 21.04]]},
    "note": "",
    "attribution": "© OSM",
}


@pytest.fixture
def sites() -> Iterator[tuple[TestClient, list, dict]]:
    """Backend giả cho tab Vị trí; `replies` cho phép từng test đổi phản hồi."""
    calls: list[tuple[str, dict]] = []
    replies = {
        "/market/recommendations": (200, RECS),
        "/market/isochrones": (200, ZONES),
        "/wemap/directions": (200, ROUTE),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/v1")
        calls.append((path, json.loads(request.content)))
        status, body = replies[path]
        return httpx.Response(status, json=body)

    for c in _client(handler):
        yield c, calls, replies


def test_recommendations_partial(sites):
    c, calls, _ = sites
    html = c.post("/ui/recommendations", data={"ward": "00166", "category": "food", "radius_m": 800}).text
    assert calls == [("/market/recommendations", {"ward": "00166", "category": "food", "radius_m": 800})]
    assert 'data-lng="105.8"' in html and "65,4" in html and "13.799 người" in html
    assert "cùng hạng đầu" in html and "&lt;b&gt;Phố X" in html


def test_recommendations_can_be_compared_in_studio(sites):
    """Từ hai điểm trở lên mới có liên kết so sánh; tên đường từ dữ liệu mở phải được mã hóa."""
    c, _, replies = sites
    assert "/studio#sites" not in c.post("/ui/recommendations", data={"ward": "00166"}).text
    one = RECS["results"][0]
    replies["/market/recommendations"] = (200, {**RECS, "results": [one, {**one, "rank": 2, "lng": 105.9}]})
    html = c.post("/ui/recommendations", data={"ward": "00166", "category": "food"}).text
    link = html.split('href="/studio#')[1].split('"')[0]
    assert link.startswith("sites&amp;category=food&amp;site=105.8%2C") and link.count("&amp;site=") == 2
    assert "%3Cb%3E" in link and "<b>" not in link


def test_site_forms_need_input_before_calling_backend(sites):
    c, calls, _ = sites
    assert "Chọn một xã, phường" in c.post("/ui/recommendations", data={"ward": ""}).text
    assert "Chọn vị trí cửa hàng" in c.post("/ui/isochrones", data={"lng": "", "lat": ""}).text
    assert "không hợp lệ" in c.post("/ui/route", data={"origin": "x", "destination": "1,2"}).text
    assert calls == []


def test_isochrones_partial_draws_large_zone_first(sites):
    c, calls, _ = sites
    data = {"lng": "105.8", "lat": "21.03", "mode": "motorbike", "direction": "outbound"}
    html = c.post("/ui/isochrones", data=data).text
    assert calls[0][1] == {"lng": 105.8, "lat": 21.03, "mode": "motorbike", "direction": "outbound"}
    geo = json.loads(html.split("data-geo='")[1].split("'")[0])
    assert [f["properties"]["minutes"] for f in geo["features"]] == [10, 5]
    assert "chưa có dữ liệu" in html and "không cộng dồn" in html


def test_route_partial_never_labels_osm_as_wemap(sites):
    c, calls, _ = sites
    html = c.post("/ui/route", data={"origin": "105.8,21.03", "destination": "105.79,21.04"}).text
    assert calls[0][1] == {"origin": [105.8, 21.03], "destination": [105.79, 21.04], "mode": "walk"}
    assert "0,67 km" in html and "8 phút" in html and "không phải WeMap" in html


def test_site_errors_are_shown_with_status_200(sites):
    c, _, replies = sites
    replies["/market/recommendations"] = (422, {"detail": [{"msg": "raw validation"}]})
    replies["/market/isochrones"] = (503, {"detail": "Thiếu mạng đường."})
    replies["/wemap/directions"] = (422, {"detail": {"message": "Hai điểm cách nhau quá xa."}})
    r = c.post("/ui/recommendations", data={"ward": "00166"})
    assert r.status_code == 200 and "mã 422" in r.text and "raw validation" not in r.text
    r = c.post("/ui/isochrones", data={"lng": "105.8", "lat": "21.03"})
    assert r.status_code == 200 and "Thiếu mạng đường." in r.text
    r = c.post("/ui/route", data={"origin": "105.8,21.03", "destination": "1,2"})
    assert r.status_code == 200 and "quá xa" in r.text


def test_wemap_car_route_only_offered_with_token(client):
    assert '<option value="car" disabled>' in client.get("/").text
    opts = Settings(_env_file=None, wemap_access_token="offline-test-only")
    app.dependency_overrides[get_settings] = lambda: opts
    assert '<option value="car" >' in client.get("/").text


def test_directory_dashboard_links_to_local_map(client):
    page = client.get("/studio").text
    assert 'id="coverage-card" hidden' in page and 'id="coverage-wards"' in page
    assert "map=local&amp;companies=off&amp;layer=coverage" in page
    assert 'id="coverage-hint"' in client.get("/?map=local").text


def test_offline_sdk_check_does_not_leak_credentials_or_attach_scripts(client):
    opts = Settings(_env_file=None, wemap_access_token="fake-browser-key")
    app.dependency_overrides[get_settings] = lambda: opts
    response = client.get("/wemap-check?reason=403&key=ignored-value")
    assert response.status_code == 200 and "403" in response.text and "testserver" in response.text
    assert all(v not in response.text for v in ("fake-browser-key", "<script", "ignored-value", "unpkg.com"))
    assert "no-store" in response.headers["cache-control"]
    html = client.get("/?layer=coverage&style=osm-liberty&companies=off&ward=00166&key=ignored-value").text
    assert "companies=off&amp;layer=coverage&amp;ward=00166" in html and "ignored-value" not in html
    assert '"wemapStyle": "osm-liberty"' in html
    filtered = client.get("/?layer=additional&market_id=place%2F1.2&min_score=0.75&key=ignored-value").text
    assert "market_id=place%2F1.2&amp;min_score=0.75" in filtered and "ignored-value" not in filtered
    opts.wemap_access_token = "key=bad value"
    assert "key=bad value" not in client.get("/").text


def test_static_urls_change_with_the_file(client):
    # Không có phiên bản, trình duyệt có thể giữ CSS cũ sau khi cập nhật và trang mất định dạng
    for page in ("/", "/studio", "/login"):
        html = client.get(page).text
        own = re.findall(r'(?:href|src)="(/static/(?:css|js)/[^"]+)"', html)
        assert own and all(re.search(r"\?v=\d+$", url) for url in own), page
        assert all(client.get(url).status_code == 200 for url in own)
        assert not re.search(r"http://testserver/static/(?:css|js)/", html)


def test_pilot_profile_shows_demand_or_says_missing():
    area = {
        "geo_code": "00166", "name": "Phường Cầu Giấy", "geography_version": "VN-2025", "population": None,
        "pop_period": None, "pop_status": None, "cafe_density": 1, "area_km2": 1, "n_cafe": 1, "n_education": 1,
        "n_office": 1, "n_transit": 1, "n_poi": 0, "n_verified": 0, "demand_index": None, "notes": [], "sources": [],
    }  # fmt: skip
    study = {
        "personas": [{"label": "Người học", "need": "Đồ uống", "want": "Giá rõ"}],
        "verdict": "Nguồn cung đã cao.",
    }
    asked = []

    def backend(has_study: bool):
        def handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path.removeprefix("/api/v1")
            asked.append(path)
            if path.endswith("/profile"):
                return httpx.Response(200, json={**area, "geo_code": path.split("/")[2]})
            return (
                httpx.Response(200, json=study)
                if has_study
                else httpx.Response(503, json={"detail": "thiếu"})
            )

        return handler

    for c in _client(backend(True)):
        html = c.get("/ui/regions/00166/profile").text
        assert "Cần: Đồ uống" in html and "Muốn: Giá rõ" in html and "Nguồn cung đã cao." in html
        assert "chưa khảo sát khách" in html
        asked.clear()
        assert "Cần:" not in c.get("/ui/regions/00001/profile").text and asked == ["/regions/00001/profile"]
    for c in _client(backend(False)):
        r = c.get("/ui/regions/00166/profile")
        assert r.status_code == 200 and "chưa có dữ liệu nghiên cứu" in r.text and "Phường Cầu Giấy" in r.text


def test_profile_links_to_other_levels():
    area = {
        "geo_code": "01", "name": "Hà Nội", "geography_version": "VN-2025", "population": None, "pop_period": None,
        "pop_status": None, "cafe_density": 1, "area_km2": 1, "n_cafe": 1, "n_education": 1, "n_office": 1,
        "n_transit": 1, "n_poi": 0, "n_verified": 0, "demand_index": None, "notes": [], "sources": [],
        "parents": [{"geo_code": "VN", "name": "Việt Nam", "level": "quoc_gia"}],
        "children": {"level": "xa_phuong", "total": 126},
    }  # fmt: skip
    for c in _client(lambda request: httpx.Response(200, json=area)):
        html = c.get("/ui/regions/01/profile").text
        assert 'data-select-area="VN">Việt Nam<' in html
        assert 'data-show-level="xa_phuong">Xem 126 xã, phường trên bản đồ<' in html


def test_public_site_says_the_company_directory_is_internal():
    for has in (True, False):

        def handler(request: httpx.Request, has: bool = has) -> httpx.Response:
            if request.url.path.endswith("/meta"):
                return httpx.Response(200, json=META | {"has_companies": has})
            return fake_backend(request)

        for c in _client(handler):
            for page in (c.get("/?map=local").text, c.get("/studio").text):
                assert ("Danh bạ công ty chỉ dùng nội bộ" in page) is not has
            assert ("data-companies" in page) is has


def test_start_step_shows_choices_and_says_when_data_is_missing():
    area = {
        "geo_code": "00001", "name": "Phường <b>A</b>", "rank": 1, "best": 1, "worst": 3, "access": 12.5, "cafes": 40,
    }  # fmt: skip
    answer = {
        "persona": {"need": "Mua nhanh", "want": "Đặt trước", "moment": "Buổi trưa", "caveat": "Chưa đếm."},
        "menu": {"budget": 30000, "total": 14, "lowest": 29000, "checked_on": "2026-12-22", "items": []},
        "areas": {"total": 51, "top": [area, area | {"geo_code": "00002"}], "asked": area | {"rank": 13}},
    }
    asked = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(dict(request.url.params))
        if asked[-1]["group"] == "x":
            return httpx.Response(422, json={"detail": []})
        return httpx.Response(200, json=answer)

    for c in _client(handler):
        html = c.get("/ui/start", params={"group": "education", "budget": 30000}).text
        assert asked[-1] == {"group": "education", "budget": "30000", "ward": "00166"}
        assert "Mua nhanh" in html and "chưa khảo sát khách" in html and "22/12/2026" in html
        assert "0/14 món mẫu trong 30.000 đ" in html and "29.000 đ" in html
        assert 'data-compare="00001,00002"' in html and "&lt;b&gt;A" in html and "hạng 1–3" in html
        assert "12,5 trường học trên km²" in html and "<b>13</b>" in html
        answer["areas"] = None
        assert "chưa có dữ liệu nghiên cứu" in c.get("/ui/start").text
        assert "không hợp lệ" in c.get("/ui/start?group=x").text


def test_site_checks_need_a_point_and_show_backend_reasons():
    item = {
        "id": "access",
        "title": "Dễ ghé không?",
        "evidence": "Đường <b>A</b>",
        "how": "Đi xem",
        "places": [],
    }
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        if sent[-1]["lng"] < 100:
            return httpx.Response(422, json={"detail": "Điểm nằm ngoài địa bàn đã nạp."})
        return httpx.Response(200, json={"items": [item], "note": "giả thuyết", "attribution": "OSM"})

    for c in _client(handler):
        assert "Chọn vị trí cửa hàng (A) trước" in c.post("/ui/site-checks", data={"lng": "", "lat": ""}).text
        assert not sent
        html = c.post("/ui/site-checks", data={"lng": 105.8, "lat": 21, "category": "food"}).text
        assert 'data-check="access"' in html and "&lt;b&gt;A" in html and sent[-1]["category"] == "food"
        assert sent[-1]["group"] is None and sent[-1]["budget"] is None
        c.post("/ui/site-checks", data={"lng": 105.8, "lat": 21, "group": "office", "budget": 35000})
        assert sent[-1]["group"] == "office" and sent[-1]["budget"] == 35000
        assert "ngoài địa bàn" in c.post("/ui/site-checks", data={"lng": 1, "lat": 21}).text


def test_missing_data_is_not_shown_as_a_low_score(client):
    html = client.post("/ui/ranking", data={}).text
    known, unknown = html.split('<details class="rank-unknown"')
    assert "Khu X" in known and "Mạnh nhất: đông dân." in known and "Khu Z" not in known
    assert "Khu Z" in unknown and "0,0" not in unknown and "chưa có dân số" in unknown
    assert unknown.lstrip().startswith(">")  # đóng sẵn
    pinned = client.post("/ui/ranking", data={"pin": ["X", "Z"]}).text
    assert '<details class="rank-unknown" open>' in pinned and "chưa đủ dữ liệu</td>" in pinned


def test_unused_weight_has_no_slider(client):
    html = client.get("/?map=local").text
    label = html.split('<label title="Nhu cầu"')[1].split("</label>")[0]
    assert label.lstrip().startswith("hidden") and "disabled" in label
    assert "nhóm không khảo sát khách hàng" in html


def test_internal_key_is_sent_and_never_shown(caplog):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("X-Internal-Key"))
        return httpx.Response(403, json={"detail": "x"}, headers={"X-Rejected": "internal-key"})

    api = BackendClient("http://backend", transport=httpx.MockTransport(handler), internal_key="khoa-thu")
    with pytest.raises(BackendError) as e:
        api.for_token("phien").meta()
    assert seen == ["khoa-thu"]
    assert "khoa-thu" not in str(e.value) + caplog.text and "INTERNAL_API_KEY" in caplog.text


def test_only_shared_data_is_cached_by_the_cdn():
    ok = BackendClient("http://b", transport=httpx.MockTransport(lambda _: httpx.Response(200, json={})))
    app.dependency_overrides[get_api] = lambda: ok
    try:
        web = TestClient(app)
        for path in PUBLIC_DATA | {"coffee/00166", "coffee/grid"}:
            assert "s-maxage=86400" in web.get(f"/api/v1/{path}").headers["Cache-Control"], path
        for path in READ_ROUTES - PUBLIC_DATA | {"coffee/report.pdf"}:
            assert "public" not in web.get(f"/api/v1/{path}").headers.get("Cache-Control", ""), path
    finally:
        app.dependency_overrides.pop(get_api)
    assert not {"projects", "scoring/secondary.csv", "companies/candidates"} & PUBLIC_DATA


@pytest.mark.parametrize(
    ("path", "body", "cached"),
    [
        ("expansion/summary", {"available": False}, False),
        ("expansion/summary", {"total": 5, "available": True}, True),
        ("regions", {"type": "FeatureCollection", "features": []}, False),
        ("regions", {"type": "FeatureCollection", "features": [{"type": "Feature"}]}, True),
    ],
)
def test_missing_data_is_not_cached(path, body, cached):
    ok = BackendClient("http://b", transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)))
    app.dependency_overrides[get_api] = lambda: ok
    try:
        r = TestClient(app).get(f"/api/v1/{path}")
    finally:
        app.dependency_overrides.pop(get_api)
    assert r.json() == body and ("s-maxage" in r.headers.get("Cache-Control", "")) == cached


def test_client_ip_comes_from_vercel(monkeypatch):
    request = Request(
        {"type": "http", "headers": [(b"x-real-ip", b"203.0.113.7")], "client": ("10.0.0.1", 1)}
    )
    for vercel, expected in ((True, "203.0.113.7"), (False, "10.0.0.1")):
        monkeypatch.setattr(
            "app.account.get_settings", lambda v=vercel: Settings(vercel=v, client_ip_header="")
        )
        assert client_ip(request) == expected


PAGE = {"Accept": "text/html,application/xhtml+xml"}


def test_missing_page_is_vietnamese_but_api_stays_json(client):
    r = client.get("/khong-co-trang-nay", headers=PAGE)
    assert r.status_code == 404 and "Không tìm thấy trang" in r.text and 'href="/"' in r.text
    assert "no-store" in r.headers["cache-control"]
    for path, extra in (("/api/v1/other", {}), ("/ui/khong-co", {}), ("/khong-co", {"HX-Request": "true"})):
        r = client.get(path, headers=PAGE | extra)
        assert r.status_code == 404 and r.headers["content-type"].startswith("application/json"), path


def test_server_error_page_hides_details(client):
    def broken():
        raise RuntimeError("bi-mat-noi-bo")

    app.dependency_overrides[get_api] = broken
    with TestClient(app, raise_server_exceptions=False) as c:
        page = c.get("/pricing", headers=PAGE)
        data = c.get("/api/v1/regions")
    assert page.status_code == data.status_code == 500
    assert "frame-ancestors" in page.headers["content-security-policy"]
    assert "Trang đang gặp lỗi" in page.text and "Thử lại" in page.text
    assert "bi-mat" not in page.text + data.text and data.json()["detail"] == "Máy chủ gặp lỗi."


def test_backend_down_page_offers_retry(down):
    r = down.get("/pricing", headers=PAGE)
    assert r.status_code == 502 and "Chưa tải được dữ liệu" in r.text and "Thử lại" in r.text


def test_guide_is_open_for_visitors(client):
    assert re.search(r'<details class="guide"\s+open>', client.get("/?map=local").text)


def test_security_headers_on_every_response(client):
    page = client.get("/", headers=PAGE)
    policy = page.headers["content-security-policy"]
    nonce = re.search(r"'nonce-([^']+)'", policy)
    assert nonce and f'<script nonce="{nonce[1]}">window.APP_CONFIG' in page.text
    script_src = next(p for p in policy.split("; ") if p.startswith("script-src"))
    assert "unsafe" not in script_src
    # Mỗi lần mở một mã mới
    assert nonce[1] not in client.get("/", headers=PAGE).headers["content-security-policy"]

    for path in ("/studio", "/khong-co", "/ui/khong-co", "/health", "/static/css/app.css"):
        r = client.get(path, headers=PAGE)
        assert r.headers["x-content-type-options"] == "nosniff", path
        assert r.headers["x-frame-options"] == "SAMEORIGIN", path
        assert ("content-security-policy" in r.headers) == r.headers["content-type"].startswith(
            "text/html"
        ), path
    # Trang tự đặt chính sách chặt hơn thì giữ nguyên
    check = client.get("/wemap-check").headers
    assert (
        "default-src 'none'" in check["content-security-policy"] and check["referrer-policy"] == "no-referrer"
    )
