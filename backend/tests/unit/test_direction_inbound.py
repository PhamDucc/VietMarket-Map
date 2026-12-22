from typing import Any

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from shapely.geometry import shape

from app.api.v1.endpoints import isochrones as isochrones_endpoint
from app.services import isochrones as isochrones_svc


def test_arrivals_inbound_reverses_split_oneway_segment():
    # One-way eastbound segment (-100, 0) -> (+300, 0) at 18 km/h (5 m/s), snapped at (0, 0).
    line = np.array([[[-100.0, 0.0], [300.0, 0.0]]])
    nodes = np.array([[1, 2]])
    rates = np.array([[18, 0]])

    out_runs = isochrones_svc.arrivals(line.copy(), nodes, rates, 60)
    out_10, out_m10 = isochrones_svc.reached(*out_runs[:4], 10)
    out_30, out_m30 = isochrones_svc.reached(*out_runs[:4], 30)
    assert out_m10 == pytest.approx(50.0)
    assert np.min(out_10[:, :, 0]) == pytest.approx(0.0)
    assert np.max(out_10[:, :, 0]) == pytest.approx(50.0)
    assert out_m30 == pytest.approx(150.0)
    assert np.max(out_30[:, :, 0]) == pytest.approx(150.0)

    in_runs = isochrones_svc.arrivals(line.copy(), nodes, rates, 60, direction="inbound")
    in_10, in_m10 = isochrones_svc.reached(*in_runs[:4], 10)
    in_30, in_m30 = isochrones_svc.reached(*in_runs[:4], 30)
    assert in_m10 == pytest.approx(50.0)
    assert np.min(in_10[:, :, 0]) == pytest.approx(-50.0)
    assert np.max(in_10[:, :, 0]) == pytest.approx(0.0)
    assert in_m30 == pytest.approx(100.0)
    assert np.min(in_30[:, :, 0]) == pytest.approx(-100.0)
    assert np.max(in_30[:, :, 0]) == pytest.approx(0.0)


def test_arrivals_inbound_multi_edge_oneway_with_walk_connector():
    # Two-edge eastbound chain at y = 25 m (25 m walk connector = 18 s).
    points = np.array([[[-200.0, 25.0], [-50.0, 25.0]], [[-50.0, 25.0], [200.0, 25.0]]])
    nodes = np.array([[10, 11], [11, 12]])
    rates = np.array([[18, 0], [18, 0]])

    out_runs = isochrones_svc.arrivals(points.copy(), nodes, rates, 60, direction="outbound")
    out_lines, out_m = isochrones_svc.reached(*out_runs[:4], 48)
    assert out_runs[4] == pytest.approx(25.0)
    assert out_m == pytest.approx(150.0)
    assert np.min(out_lines[:, :, 0]) == pytest.approx(0.0)
    assert np.max(out_lines[:, :, 0]) == pytest.approx(150.0)

    in_runs = isochrones_svc.arrivals(points.copy(), nodes, rates, 60, direction="inbound")
    in_lines, in_m = isochrones_svc.reached(*in_runs[:4], 48)
    assert in_runs[4] == pytest.approx(25.0)
    assert in_m == pytest.approx(150.0)
    assert np.min(in_lines[:, :, 0]) == pytest.approx(-150.0)
    assert np.max(in_lines[:, :, 0]) == pytest.approx(0.0)


def test_bands_and_endpoint_direction_default_and_inbound(monkeypatch: pytest.MonkeyPatch):
    data = (
        np.array([[1057990000, 210200000, 1058030000, 210200000]], dtype=np.int32),
        np.array([[1, 2]], dtype=np.int64),
        np.array([[0, 0, 18, 0]], dtype=np.uint8),
    )

    out_res = isochrones_svc.bands(data, 105.800, 21.020, "motorbike", [5])
    assert out_res["direction"] == "outbound"
    out_minx, _, out_maxx, _ = shape(out_res["bands"][0]["geometry"]).bounds
    assert out_maxx > 105.801
    assert out_minx > 105.7995

    in_res = isochrones_svc.bands(data, 105.800, 21.020, "motorbike", [5], direction="inbound")
    assert in_res["direction"] == "inbound"
    in_minx, _, in_maxx, _ = shape(in_res["bands"][0]["geometry"]).bounds
    assert in_minx < 105.7992
    assert in_maxx < 105.8005

    monkeypatch.setattr(isochrones_svc, "check_center", lambda *_: None)
    monkeypatch.setattr(isochrones_svc, "network", lambda: ("2025-05-01", data))
    monkeypatch.setattr(isochrones_svc, "metrics", lambda *_: None)

    app = FastAPI()
    app.include_router(isochrones_endpoint.router)
    client = TestClient(app)

    default_resp = client.post(
        "/market/isochrones",
        json={"lng": 105.800, "lat": 21.020, "mode": "motorbike", "minutes": [5]},
    )
    assert default_resp.status_code == 200
    assert default_resp.json()["direction"] == "outbound"

    inbound_resp = client.post(
        "/market/isochrones",
        json={
            "lng": 105.800,
            "lat": 21.020,
            "mode": "motorbike",
            "direction": "inbound",
            "minutes": [5],
        },
    )
    assert inbound_resp.status_code == 200
    inbound_body: dict[str, Any] = inbound_resp.json()
    assert inbound_body["direction"] == "inbound"
    minx, _, maxx, _ = shape(inbound_body["bands"][0]["geometry"]).bounds
    assert minx < 105.7992 and maxx < 105.8005

    bad_resp = client.post(
        "/market/isochrones",
        json={"lng": 105.800, "lat": 21.020, "direction": "both"},
    )
    assert bad_resp.status_code == 422
