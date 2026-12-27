import pytest

pytestmark = pytest.mark.db


def test_rings(client):
    url = "/api/v1/locations/analyze"
    rings = client.post(url, json={"lng": 105.785, "lat": 21.025}).json()["rings"]
    small, big = rings
    assert (small["radius_m"], big["radius_m"]) == (400, 800)
    assert small["counts"]["cafe"] == 2
    assert big["counts"]["cafe"] >= 3
    assert small["area_km2"] == pytest.approx(0.503, abs=0.005)
    assert small["verified_sites"] == 0 and 145 < small["nearest_cafe_m"] < 160
    assert small["population_estimate"] > 0
    assert client.post(url, json={"lng": 21, "lat": 105}).status_code == 422
    assert client.post(url, json={"lng": 105.6, "lat": 21}).status_code == 422


@pytest.mark.parametrize(
    "points",
    [
        [[0, 0], [1, 1], [2, 0], [3, 1]],
        [[0, 0], [1, 1], [0, 1], [1, 0], [0, 0]],
        [[0, 0], [1, 91], [2, 0], [0, 0]],
        [[0, 0], [1, 2, 3], [2, 0], [0, 0]],
    ],
)
def test_bad_polygon(client, points):
    payload = {"polygon": {"type": "Polygon", "coordinates": [points]}}
    assert client.post("/api/v1/survey/count", json=payload).status_code == 422


def test_cross_layer_search(client):
    res = client.get("/api/v1/search/places", params={"q": "quan mau", "kind": "all"}).json()["results"]
    assert len(res) == 4 and {r["kind"] for r in res} == {"poi"}
    assert client.get("/api/v1/regions/TEST-A/profile").json()["population_density"] > 0


def test_other_versions_excluded_from_hanoi_coverage(client):
    assert client.get("/api/v1/regions/coverage").json()["wards"] == 0


def test_site_checklist(client):
    url = "/api/v1/locations/checklist"
    r = client.post(url, json={"lng": 105.785, "lat": 21.025})
    assert r.status_code == 200, r.text
    items = {i["id"]: i for i in r.json()["items"]}
    assert "2 quán cà phê trong 400 m" in items["competition"]["evidence"]
    assert 145 < items["competition"]["places"][0]["distance_m"] < 160
    chosen = client.post(
        url, json={"lng": 105.785, "lat": 21.025, "group": "transit", "budget": 40000}
    ).json()
    assert "người đi lại" in next(i["how"] for i in chosen["items"] if i["id"] == "customers")
    assert client.post(url, json={"lng": 105.785, "lat": 21.025, "group": "x"}).status_code == 422
    assert "người trong 400 m" in items["residents"]["evidence"]
    assert client.post(url, json={"lng": 105.6, "lat": 21}).status_code == 422
    assert client.post(url, json={"lng": 105.785, "lat": 21.025, "category": "x"}).status_code == 422
