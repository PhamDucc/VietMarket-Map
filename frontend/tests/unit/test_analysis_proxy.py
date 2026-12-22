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
