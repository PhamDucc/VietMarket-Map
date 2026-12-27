import pytest

pytestmark = pytest.mark.backend


def test_post_reaches_backend(pro_client):
    client = pro_client
    # Invalid mode must reach FastAPI validation without loading a network or token.
    r = client.post("/api/v1/market/isochrones", json={"lng": 105.8, "lat": 21, "mode": "plane"})
    assert r.status_code == 422
    assert any(error["loc"][-1] == "mode" for error in r.json()["detail"])
    r = client.post("/api/v1/market/recommendations", json={"ward": "99999"})
    assert r.status_code == 404 and "Hà Nội" in r.json()["detail"]
