from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints import isochrones as isochrones_endpoint
from app.api.v1.endpoints import recommendations as recommendations_endpoint
from app.services import isochrones as isochrones_svc
from app.services import market_area
from app.services import recommendations as recommendations_svc


def zero_counts(**overrides: int) -> dict[str, int]:
    counts = dict.fromkeys(market_area.CATEGORIES, 0)
    counts.update(overrides)
    return counts


def make_candidate(i: int, j: int, lng: float, lat: float, access_m: float) -> dict[str, Any]:
    return {
        "i": i,
        "j": j,
        "road": f"Pho Mau {i}-{j}",
        "osm_id": 1000 + i * 10 + j,
        "lng": lng,
        "lat": lat,
        "access_m": access_m,
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [lng - 0.001, lat - 0.001],
                    [lng + 0.001, lat - 0.001],
                    [lng + 0.001, lat + 0.001],
                    [lng - 0.001, lat + 0.001],
                    [lng - 0.001, lat - 0.001],
                ]
            ],
        },
    }


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(isochrones_endpoint.router)
    app.include_router(recommendations_endpoint.router)
    return TestClient(app)


def test_isochrones_route_default_and_motorbike_happy_path(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    calls: dict[str, list[Any]] = {"center": [], "bands": [], "metrics": []}

    def fake_check_center(lng: float, lat: float) -> None:
        calls["center"].append((lng, lat))

    def fake_network() -> tuple[str, tuple[str]]:
        return "2025-05-01", ("stub_graph",)

    def fake_bands(data: Any, lng: float, lat: float, mode: str, minutes: list[int]) -> dict[str, Any]:
        calls["bands"].append((data, lng, lat, mode, minutes))
        return {
            "mode": mode,
            "center": [lng, lat],
            "snap_distance_m": 12.5,
            "snapped": [lng, lat],
            "cell_m": 20,
            "speed_kmh": [3, 5] if mode == "walk" else [10, 15, 20],
            "note": "stub",
            "bands": [
                {
                    "minutes": m,
                    "road_length_m": float(m * 100),
                    "geometry": {"type": "Polygon", "coordinates": []},
                }
                for m in sorted(minutes)
            ],
        }

    def fake_metrics(zones: list[dict[str, Any]]) -> None:
        calls["metrics"].append([z["minutes"] for z in zones])
        for z in zones:
            z.update(
                area_km2=0.5,
                wards_touched=1,
                area_coverage=1.0,
                population_estimate=z["minutes"] * 1000,
                counts=zero_counts(cafe=z["minutes"]),
            )

    monkeypatch.setattr(isochrones_svc, "check_center", fake_check_center)
    monkeypatch.setattr(isochrones_svc, "network", fake_network)
    monkeypatch.setattr(isochrones_svc, "bands", fake_bands)
    monkeypatch.setattr(isochrones_svc, "metrics", fake_metrics)

    resp_default = client.post("/market/isochrones", json={"lng": 105.8, "lat": 21.02})
    assert resp_default.status_code == 200
    body = resp_default.json()
    assert body["mode"] == "walk"
    assert body["snapshot"] == "2025-05-01"
    assert body["population_source"] == "hn_plan 2025"
    assert body["attribution"] == "© OpenStreetMap contributors, ODbL 1.0"
    assert [b["minutes"] for b in body["bands"]] == [5, 10, 15]
    assert [b["population_estimate"] for b in body["bands"]] == [5000, 10000, 15000]
    assert body["bands"][0]["counts"]["cafe"] == 5

    resp_moto = client.post(
        "/market/isochrones",
        json={"lng": 105.81, "lat": 21.03, "mode": "motorbike", "minutes": [10, 5]},
    )
    assert resp_moto.status_code == 200
    moto_body = resp_moto.json()
    assert moto_body["mode"] == "motorbike"
    assert [b["minutes"] for b in moto_body["bands"]] == [5, 10]

    assert calls["center"] == [(105.8, 21.02), (105.81, 21.03)]
    assert calls["bands"] == [
        (("stub_graph",), 105.8, 21.02, "walk", [5, 10, 15]),
        (("stub_graph",), 105.81, 21.03, "motorbike", [10, 5]),
    ]
    assert calls["metrics"] == [[5, 10, 15], [5, 10]]


@pytest.mark.parametrize(
    "payload",
    [
        {"lng": 105.8, "lat": 21.02, "mode": "car"},
        {"lng": 105.8, "lat": 21.02, "mode": "bicycle"},
        {"lng": 105.8, "lat": 21.02, "mode": ""},
        {"lng": 105.8, "lat": 21.02, "minutes": []},
        {"lng": 105.8, "lat": 21.02, "minutes": [5, 5]},
        {"lng": 105.8, "lat": 21.02, "minutes": [20]},
        {"lng": 105.8, "lat": 21.02, "minutes": [5, 10, 15, 20]},
        {"lng": 105.8, "lat": 21.02, "minutes": [5.0]},
        {"lng": 105.8, "lat": 21.02, "minutes": ["5"]},
        {"lng": 181, "lat": 21.02},
        {"lng": 105.8, "lat": -91},
        {"lng": "105.8", "lat": 21.02},
        {"lng": 105.8, "lat": True},
        {"lat": 21.02},
        {"lng": 105.8, "lat": 21.02, "extra": 1},
    ],
)
def test_isochrones_route_invalid_mode_and_inputs_return_422(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, payload: dict[str, Any]
):
    monkeypatch.setattr(isochrones_svc, "check_center", lambda *_: pytest.fail("should not check center"))
    monkeypatch.setattr(isochrones_svc, "network", lambda: pytest.fail("should not load network"))

    assert client.post("/market/isochrones", json=payload).status_code == 422


def test_isochrones_route_center_outside_hanoi_returns_422(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(market_area, "query_one", lambda *_: None)
    monkeypatch.setattr(isochrones_svc, "network", lambda: pytest.fail("should not load network"))

    resp = client.post("/market/isochrones", json={"lng": 106.7, "lat": 10.77})
    assert resp.status_code == 422
    assert "ngoài" in resp.json()["detail"]


def test_isochrones_route_missing_graph_returns_503(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Any
):
    isochrones_svc.read_graph.cache_clear()
    monkeypatch.setattr(isochrones_svc, "check_center", lambda *_: None)
    monkeypatch.setattr(isochrones_svc, "RAW_DIR", tmp_path / "missing_raw")

    resp = client.post("/market/isochrones", json={"lng": 105.8, "lat": 21.02})
    assert resp.status_code == 503
    assert "Thiếu mạng đường Hà Nội" in resp.json()["detail"]


def test_recommendations_route_filtering_ranking_spacing_limit_and_flags(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    zones = [
        # Eligible (4)
        make_candidate(0, 0, 105.800, 21.020, 1000.0),  # best, 0 competitor
        make_candidate(0, 1, 105.801, 21.020, 550.0),  # ~103.96 m from (0, 0)
        make_candidate(1, 0, 105.805, 21.020, 0.0),  # ~519.8 m from (0, 0), sparse_pois
        make_candidate(2, 0, 105.810, 21.020, 0.0),  # lowest score
        # Ineligible (5)
        make_candidate(3, 0, 105.815, 21.020, 500.0),  # counts is None
        make_candidate(3, 1, 105.820, 21.020, 500.0),  # all counts zero
        make_candidate(3, 2, 105.825, 21.020, 500.0),  # population_estimate is None
        make_candidate(3, 3, 105.830, 21.020, 500.0),  # area_coverage < 0.9
        make_candidate(3, 4, 105.835, 21.020, 500.0),  # area_coverage > 1.01
    ]
    metrics_by_ij: dict[tuple[int, int], dict[str, Any]] = {
        (0, 0): {
            "area_coverage": 1.0,
            "population_estimate": 1000,
            "counts": zero_counts(education=4, cafe=0, food=2),
        },
        (0, 1): {
            "area_coverage": 1.0,
            "population_estimate": 550,
            "counts": zero_counts(education=2, cafe=1, food=2),
        },
        (1, 0): {
            "area_coverage": 0.95,
            "population_estimate": 0,
            "counts": zero_counts(cafe=1),
        },
        (2, 0): {
            "area_coverage": 0.95,
            "population_estimate": 0,
            "counts": zero_counts(cafe=4, food=1),
        },
        (3, 0): {"area_coverage": 0.95, "population_estimate": 500, "counts": None},
        (3, 1): {"area_coverage": 0.95, "population_estimate": 500, "counts": zero_counts()},
        (3, 2): {
            "area_coverage": 0.95,
            "population_estimate": None,
            "counts": zero_counts(cafe=2, food=4),
        },
        (3, 3): {
            "area_coverage": 0.89,
            "population_estimate": 500,
            "counts": zero_counts(cafe=2, food=4),
        },
        (3, 4): {
            "area_coverage": 1.02,
            "population_estimate": 500,
            "counts": zero_counts(cafe=2, food=4),
        },
    }

    monkeypatch.setattr(
        recommendations_svc,
        "query_one",
        lambda *_: {"name": "Phuong Mau", "sqm": 5_000_000, "extent": 10_000_000, "has_supply": True},
    )
    monkeypatch.setattr(recommendations_svc, "candidates", lambda *_args: [dict(z) for z in zones])

    def fake_metrics(items: list[dict[str, Any]]) -> None:
        for item in items:
            item.update(metrics_by_ij[(item["i"], item["j"])])

    monkeypatch.setattr(recommendations_svc, "metrics", fake_metrics)

    resp_spaced = client.post(
        "/market/recommendations",
        json={"ward": "00166", "category": "cafe", "radius_m": 400, "spacing_m": 300, "limit": 2},
    )
    assert resp_spaced.status_code == 200
    body = resp_spaced.json()
    assert body["ward"] == "00166"
    assert body["name"] == "Phuong Mau"
    assert body["category"] == "cafe"
    assert body["grid_m"] == 317
    assert body["status"] == "ok"
    assert body["population_source"] == "hn_plan 2025"
    assert body["attribution"] == "© OpenStreetMap contributors, ODbL 1.0"
    assert body["candidate_count"] == 9
    assert body["eligible_count"] == 4
    assert [(r["rank"], r["i"], r["j"], r["score"]) for r in body["results"]] == [
        (1, 0, 0, 100.0),
        (2, 1, 0, 15.0),
    ]
    assert body["results"][0]["flags"] == ["no_observed_competitor"]
    assert body["results"][0]["contributions"] == {
        "population": 40.0,
        "anchors": 25.0,
        "access": 15.0,
        "competition": 20.0,
    }
    assert body["results"][1]["flags"] == ["sparse_pois"]

    resp_dense = client.post(
        "/market/recommendations",
        json={"ward": "00166", "category": "cafe", "spacing_m": 100, "limit": 5},
    )
    assert resp_dense.status_code == 200
    dense_results = resp_dense.json()["results"]
    assert [(r["rank"], r["i"], r["j"], r["score"]) for r in dense_results] == [
        (1, 0, 0, 100.0),
        (2, 0, 1, 57.75),
        (3, 1, 0, 15.0),
        (4, 2, 0, 0.0),
    ]
    assert dense_results[1]["flags"] == []


def test_recommendations_route_tie_breaking_anchor_exclusion_and_custom_weights(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(
        recommendations_svc,
        "query_one",
        lambda *_: {"name": "Phuong Mau", "sqm": 4_000_000, "extent": 4_000_000, "has_supply": True},
    )

    tie_zones = [
        make_candidate(2, 1, 105.805, 21.020, 500.0),
        make_candidate(1, 2, 105.800, 21.020, 500.0),
    ]
    monkeypatch.setattr(recommendations_svc, "candidates", lambda *_args: [dict(z) for z in tie_zones])

    def tie_metrics(items: list[dict[str, Any]]) -> None:
        for item in items:
            item.update(
                area_coverage=1.0,
                population_estimate=1000,
                counts=zero_counts(office=3, education=2, market=1, cafe=5),
            )

    monkeypatch.setattr(recommendations_svc, "metrics", tie_metrics)

    tie_resp = client.post("/market/recommendations", json={"ward": "00166", "category": "office"})
    assert tie_resp.status_code == 200
    tie_results = tie_resp.json()["results"]
    assert [(r["rank"], r["i"], r["j"], r["score"]) for r in tie_results] == [
        (1, 1, 2, 50.0),
        (2, 2, 1, 50.0),
    ]
    assert tie_results[0]["indicators"]["anchors"] == 3
    assert tie_results[0]["indicators"]["competition"] == 3

    weight_zones = [
        make_candidate(0, 0, 105.800, 21.020, 1000.0),
        make_candidate(0, 1, 105.805, 21.020, 100.0),
    ]
    weight_metrics = {
        (0, 0): {
            "area_coverage": 1.0,
            "population_estimate": 5000,
            "counts": zero_counts(office=5, education=10),
        },
        (0, 1): {
            "area_coverage": 1.0,
            "population_estimate": 100,
            "counts": zero_counts(office=1),
        },
    }
    monkeypatch.setattr(recommendations_svc, "candidates", lambda *_args: [dict(z) for z in weight_zones])

    def apply_weight_metrics(items: list[dict[str, Any]]) -> None:
        for item in items:
            item.update(weight_metrics[(item["i"], item["j"])])

    monkeypatch.setattr(recommendations_svc, "metrics", apply_weight_metrics)

    custom_weights = {"population": 0, "anchors": 0, "access": 0, "competition": 100}
    w_resp = client.post(
        "/market/recommendations",
        json={"ward": "00166", "category": "office", "weights": custom_weights},
    )
    assert w_resp.status_code == 200
    w_body = w_resp.json()
    assert w_body["weights"] == custom_weights
    assert [(r["rank"], r["i"], r["j"], r["score"]) for r in w_body["results"]] == [
        (1, 0, 1, 100.0),
        (2, 0, 0, 0.0),
    ]
    assert w_body["results"][0]["contributions"] == {
        "population": 0.0,
        "anchors": 0.0,
        "access": 0.0,
        "competition": 100.0,
    }


def test_recommendations_route_ward_missing_no_supply_and_no_candidates(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(recommendations_svc, "query_one", lambda *_: None)
    monkeypatch.setattr(
        recommendations_svc, "candidates", lambda *_: pytest.fail("should not query candidates")
    )
    resp_404 = client.post("/market/recommendations", json={"ward": "99999"})
    assert resp_404.status_code == 404
    assert resp_404.json()["detail"] == "Không tìm thấy xã/phường Hà Nội."

    monkeypatch.setattr(
        recommendations_svc,
        "query_one",
        lambda *_: {"name": "Phuong Mau", "sqm": 2_000_000, "extent": 3_000_000, "has_supply": False},
    )
    resp_no_supply = client.post("/market/recommendations", json={"ward": "00166"})
    assert resp_no_supply.status_code == 422
    assert resp_no_supply.json()["detail"] == "Chưa có dữ liệu ngành để so sánh."

    monkeypatch.setattr(
        recommendations_svc,
        "query_one",
        lambda *_: {"name": "Phuong Mau", "sqm": 2_000_000, "extent": 3_000_000, "has_supply": True},
    )
    monkeypatch.setattr(recommendations_svc, "candidates", lambda *_: [])
    monkeypatch.setattr(recommendations_svc, "metrics", lambda *_: pytest.fail("should not compute metrics"))
    resp_empty = client.post("/market/recommendations", json={"ward": "00166"})
    assert resp_empty.status_code == 422
    assert resp_empty.json()["detail"] == "Chưa tìm được đường công cộng phù hợp trong địa bàn."


def test_recommendations_route_insufficient_comparison_zero_or_one_eligible(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(
        recommendations_svc,
        "query_one",
        lambda *_: {"name": "Phuong Mau", "sqm": 2_000_000, "extent": 3_000_000, "has_supply": True},
    )
    pair = [
        make_candidate(0, 0, 105.800, 21.020, 400.0),
        make_candidate(0, 1, 105.805, 21.020, 400.0),
    ]
    monkeypatch.setattr(recommendations_svc, "candidates", lambda *_args: [dict(z) for z in pair])

    def one_eligible_metrics(items: list[dict[str, Any]]) -> None:
        items[0].update(area_coverage=0.95, population_estimate=1000, counts=zero_counts(cafe=2))
        items[1].update(area_coverage=0.85, population_estimate=1000, counts=zero_counts(cafe=2))

    monkeypatch.setattr(recommendations_svc, "metrics", one_eligible_metrics)
    resp_one = client.post("/market/recommendations", json={"ward": "00166"})
    assert resp_one.status_code == 200
    one_body = resp_one.json()
    assert one_body["status"] == "insufficient_comparison"
    assert one_body["candidate_count"] == 2
    assert one_body["eligible_count"] == 1
    assert len(one_body["results"]) == 1
    assert one_body["results"][0]["rank"] == 1
    assert one_body["results"][0]["score"] == 50.0

    def zero_eligible_metrics(items: list[dict[str, Any]]) -> None:
        items[0].update(area_coverage=0.80, population_estimate=1000, counts=zero_counts(cafe=2))
        items[1].update(area_coverage=0.95, population_estimate=None, counts=zero_counts(cafe=2))

    monkeypatch.setattr(recommendations_svc, "metrics", zero_eligible_metrics)
    resp_zero = client.post("/market/recommendations", json={"ward": "00166"})
    assert resp_zero.status_code == 200
    zero_body = resp_zero.json()
    assert zero_body["status"] == "insufficient_comparison"
    assert zero_body["candidate_count"] == 2
    assert zero_body["eligible_count"] == 0
    assert zero_body["results"] == []


@pytest.mark.parametrize(
    "payload",
    [
        {"ward": "166"},
        {"ward": "0016a"},
        {"ward": "001660"},
        {"ward": ""},
        {"ward": "00166", "category": "unknown"},
        {"ward": "00166", "category": ""},
        {"ward": "00166", "radius_m": 199},
        {"ward": "00166", "radius_m": 1001},
        {"ward": "00166", "radius_m": 400.0},
        {"ward": "00166", "radius_m": True},
        {"ward": "00166", "limit": 0},
        {"ward": "00166", "limit": 16},
        {"ward": "00166", "limit": True},
        {"ward": "00166", "spacing_m": 99},
        {"ward": "00166", "spacing_m": 2001},
        {"ward": "00166", "spacing_m": True},
        {"ward": "00166", "weights": {"bad_key": 10}},
        {"ward": "00166", "weights": {"population": -1}},
        {"ward": "00166", "weights": {"population": 101}},
        {"ward": "00166", "weights": {"population": True}},
        {"ward": "00166", "weights": {"population": 0, "anchors": 0, "access": 0, "competition": 0}},
        {"ward": "00166", "weights": [1, 2, 3, 4]},
        {"ward": "00166", "extra": 1},
        {},
    ],
)
def test_recommendations_route_invalid_inputs_return_422(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, payload: dict[str, Any]
):
    monkeypatch.setattr(recommendations_svc, "query_one", lambda *_: pytest.fail("should not query DB"))

    assert client.post("/market/recommendations", json=payload).status_code == 422
