import httpx
import pytest
from fastapi.testclient import TestClient

from app.api_client import BackendClient, get_api
from app.main import app


@pytest.mark.parametrize(
    "path",
    [
        "market/isochrones",
        "locations/analyze",
        "market/recommendations",
        "survey/count",
        "wemap/search",
        "wemap/poi",
        "wemap/location",
        "wemap/company",
        "wemap/directions",
    ],
)
def test_analytics_only(path):
    calls = []

    def handle(r):
        calls.append((r.method, r.url.path, r.content))
        return httpx.Response(422, json={"detail": "invalid"})

    backend = BackendClient("http://fake", transport=httpx.MockTransport(handle))
    app.dependency_overrides[get_api] = lambda: backend
    try:
        with TestClient(app) as client:
            r = client.post("/api/v1/" + path, json={"x": 1})
            assert r.status_code == 422 and r.json() == {"detail": "invalid"}
            assert client.post("/api/v1/other", json={}).status_code == 404
            assert calls == [("POST", "/api/v1/" + path, b'{"x":1}')]
    finally:
        app.dependency_overrides.pop(get_api)
        backend.close()


@pytest.mark.parametrize("path", ["companies/industries", "companies/communes", "companies/address-context"])
def test_company_context_reads(path):
    def handle(request):
        assert request.method == "GET" and request.url.path == "/api/v1/" + path
        assert request.url.params["site_id"] == "HN-1"
        return httpx.Response(200, json={"results": []})

    backend = BackendClient("http://fake", transport=httpx.MockTransport(handle))
    app.dependency_overrides[get_api] = lambda: backend
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/" + path + "?site_id=HN-1").json() == {"results": []}
            assert client.post("/api/v1/" + path, json={}).status_code == 404
    finally:
        app.dependency_overrides.pop(get_api)
        backend.close()


def test_get_errors_and_quota_guard():
    calls = []

    def handle(r):
        calls.append(r.url.path)
        if r.url.path.endswith("status"):
            raise httpx.ConnectError("offline")
        return httpx.Response(503, json={"detail": "not imported"})

    backend = BackendClient("http://fake", transport=httpx.MockTransport(handle))
    app.dependency_overrides[get_api] = lambda: backend
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/other").status_code == 404
            assert client.post("/api/v1/wemap/company", json={"request_wemap": True}).status_code == 403
            assert not calls
            r = client.get("/api/v1/regions/aliases?q=test")
            assert r.status_code == 503 and r.json()["detail"] == "not imported"
            r = client.get("/api/v1/wemap/status", headers={"HX-Request": "true"})
            assert r.status_code == 502 and "detail" in r.json()
    finally:
        app.dependency_overrides.pop(get_api)
        backend.close()
