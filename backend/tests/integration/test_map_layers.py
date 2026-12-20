import pytest

pytestmark = pytest.mark.db


def test_map_page_and_ward_search(client):
    path = "/api/v1/pois"
    page = client.get(path, params={"ward": "TEST-A", "limit": 2}).json()
    assert page["total"] == 7 and len(page["features"]) == 2 and page["has_more"]
    end = client.get(path, params={"ward": "TEST-A", "offset": 7}).json()
    assert end["total"] == 7 and end["features"] == [] and not end["has_more"]
    assert client.get(path, params={"category": "cafe", "ward": "TEST-B"}).json()["total"] == 1


def test_street_layer(client):
    res = client.get("/api/v1/roads?ward=TEST-A&q=pho&highway=residential")
    assert res.status_code == 200 and res.json()["total"] == 0
    assert client.get("/api/v1/roads?bbox=105,22,106,21").status_code == 400
