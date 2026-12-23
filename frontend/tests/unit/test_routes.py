"""Route của frontend với backend giả (httpx.MockTransport): không cần mạng hay database."""

import json
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api_client import BackendClient, get_api
from app.config import Settings, get_settings
from app.main import app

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
    "recommendation": "Cần khảo sát",
    "contributions": {},
    "base": 0.0,
    "missing": [],
    "flags": [],
    "raw": {},
}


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
                "labels": META["weight_labels"],
                "short_labels": META["weight_short_labels"],
                "max_compare": META["max_compare"],
                "disclaimer": "thử nghiệm",
                "results": [ROW],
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


@pytest.fixture
def down() -> Iterator[TestClient]:
    yield from _client(down_backend)


def test_index_uses_meta_from_backend(client):
    html = client.get("/").text
    assert "DỮ LIỆU DEMO" in html
    assert 'title="Quy mô"' in html and "<span>QM</span>" in html
    assert "Chưa có token WeMap" in html and "wemap-gl.js" not in html


def test_index_when_backend_down_still_renders(down):
    r = down.get("/")
    assert r.status_code == 200
    assert "Không kết nối được backend" in r.text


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
    assert "CT <b>0</b>" in html and "QM <b>30</b>" in html
    assert "tối đa 2" in html


def test_survey_count_invalid(client):
    assert "không hợp lệ" in client.post("/ui/survey-count", data={"polygon": "khong-phai-json"}).text
    assert "không hợp lệ" in client.post("/ui/survey-count", data={"polygon": "{}"}).text


def test_api_proxy(client):
    r = client.get("/api/v1/regions", params={"level": "xa_phuong"})
    assert r.status_code == 200 and r.json()["type"] == "FeatureCollection"
