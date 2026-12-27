"""Gọi JSON API /api/v1 trên database test đã nạp tests/fixtures/test_areas.geojson."""

import pytest

pytestmark = pytest.mark.db

SQUARE_A = {
    "type": "Polygon",
    "coordinates": [
        [
            [105.7801, 21.0201],
            [105.7899, 21.0201],
            [105.7899, 21.0299],
            [105.7801, 21.0299],
            [105.7801, 21.0201],
        ]
    ],
}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_meta(client):
    m = client.get("/api/v1/meta").json()
    assert m["n_areas"] == 2
    assert m["n_pois"] == 12
    assert m["has_demo"] is False
    assert m["weights"]["size"] == 30


def test_regions_geojson(client):
    fc = client.get("/api/v1/regions").json()
    assert fc["type"] == "FeatureCollection"
    props = {f["properties"]["geo_code"]: f["properties"] for f in fc["features"]}
    assert set(props) == {"TEST-A", "TEST-B"}
    assert props["TEST-A"]["n_cafe"] == 3
    assert props["TEST-A"]["cafe_density"] > 0
    assert fc["features"][0]["geometry"]["type"] in ("Polygon", "MultiPolygon")


def test_regions_cafe_gap_hides_wards_without_recorded_cafes(client, monkeypatch):
    # Chưa ghi nhận quán nào thì để trống, nhiều hơn mức chung thì là 0, không phải số âm
    rows = [
        {"geo_code": "TEST-A", "gap": 4.26, "confidence": "observed"},
        {"geo_code": "TEST-B", "gap": 99.0, "confidence": "exploratory"},
    ]
    monkeypatch.setattr("app.services.regions.market_gaps", lambda _: {"results": rows})

    def gaps():
        features = client.get("/api/v1/regions", params={"level": "xa_phuong"}).json()["features"]
        return {f["properties"]["geo_code"]: f["properties"]["cafe_gap"] for f in features}

    assert gaps() == {"TEST-A": 4.3, "TEST-B": None}
    rows[0]["gap"] = -7.0
    assert gaps()["TEST-A"] == 0


def test_regions_filter_by_level(client):
    assert len(client.get("/api/v1/regions", params={"level": "xa_phuong"}).json()["features"]) == 2
    assert client.get("/api/v1/regions", params={"level": "tinh"}).json()["features"] == []


def test_profile_counts_and_notes(client):
    p = client.get("/api/v1/regions/TEST-A/profile").json()
    assert (p["n_cafe"], p["n_education"], p["n_office"], p["n_transit"]) == (3, 2, 1, 1)
    assert p["n_verified"] == 1
    assert p["population"] == 20000 and p["pop_status"] == "modeled"
    assert any("ước tính" in n for n in p["notes"])
    assert p["sources"][0]["source_id"] == "test"


def test_profile_without_population_says_so(client):
    p = client.get("/api/v1/regions/TEST-B/profile").json()
    assert p["population"] is None
    assert "Chưa có dữ liệu dân số cho địa bàn này." in p["notes"]


def test_profile_404(client):
    assert client.get("/api/v1/regions/KHONG-CO/profile").status_code == 404


def test_pois_filters(client):
    all_pois = client.get("/api/v1/pois").json()["features"]
    assert len(all_pois) == 12
    cafes = client.get("/api/v1/pois", params={"category": "cafe"}).json()["features"]
    assert {f["properties"]["category"] for f in cafes} == {"cafe"} and len(cafes) == 5
    in_a = client.get("/api/v1/pois", params={"bbox": "105.78,21.02,105.79,21.03"}).json()["features"]
    assert len(in_a) == 7
    assert client.get("/api/v1/pois", params={"bbox": "1,2"}).status_code == 400


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("Khu mẫu Á", "TEST-A"),
        ("khu mau a", "TEST-A"),  # gõ không dấu
        ("BÌNH", "TEST-B"),
        ("test-b", "TEST-B"),  # tìm theo mã địa bàn
    ],
)
def test_search_places(client, q, expected):
    r = client.get("/api/v1/search/places", params={"q": q}).json()
    assert r["results"][0]["geo_code"] == expected


def test_search_no_result_explains(client):
    r = client.get("/api/v1/search/places", params={"q": "zzz"}).json()
    assert r["results"] == [] and r["message"]


def test_survey_count_in_polygon(client):
    r = client.post("/api/v1/survey/count", json={"polygon": SQUARE_A}).json()
    assert r["counts"] == {
        "cafe": 3,
        "education": 2,
        "office": 1,
        "transit": 1,
        "market": 0,
        "food": 0,
        "health": 0,
        "finance": 0,
        "retail": 0,
    }
    assert r["wards_touched"] == 1
    assert 18000 < r["population_estimate"] <= 20000
    assert 1.0 < r["area_km2"] < 1.3


def test_survey_count_rejects_bad_polygon(client):
    bad = {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [0, 0]]]}
    assert client.post("/api/v1/survey/count", json={"polygon": bad}).status_code == 422


def test_rank_and_weights(client):
    r = client.post("/api/v1/scoring/rank", json={}).json()
    assert len(r["results"]) == 2
    assert r["weights"]["competition"] == 20
    assert [(x["geo_code"], x["eligible"], x["rank"]) for x in r["results"]] == [
        ("TEST-A", True, 1),
        ("TEST-B", False, 0),
    ]
    assert [x["status"] for x in r["results"]][1] == "unknown" and r["summary"]["unknown"] == 1
    assert sum(r["summary"][k] for k in ("ahead", "below", "unknown")) == 2
    # Dữ liệu mẫu không có nhu cầu trực tiếp: tỷ trọng chia lại cho ba chỉ tiêu, giao diện biết để ẩn thanh.
    assert "demand" not in r["shares"] and sum(r["shares"].values()) == pytest.approx(100)
    assert client.get("/api/v1/meta").json()["unused_weights"] == ["demand"]
    zero = dict.fromkeys(r["weights"], 0)
    assert client.post("/api/v1/scoring/rank", json={"weights": zero}).status_code == 422
    assert client.post("/api/v1/scoring/rank", json={"codes": []}).json()["results"] == []
    body = {"weights": {"size": 0, "demand": 0}}
    all_scores = client.post("/api/v1/scoring/rank", json=body).json()["results"]
    subset = client.post("/api/v1/scoring/rank", json={**body, "codes": ["TEST-A"]}).json()["results"]
    assert subset == [x for x in all_scores if x["geo_code"] == "TEST-A"]
    r0 = client.post("/api/v1/scoring/rank", json={"weights": {"competition": 0}}).json()
    assert r0["weights"]["competition"] == 0
    only_b = client.post("/api/v1/scoring/rank", json={"codes": ["TEST-B"]}).json()
    assert [x["geo_code"] for x in only_b["results"]] == ["TEST-B"]
