import numpy as np
import pytest
from fastapi import HTTPException

from app.services import isochrones as isochrones_svc
from app.services import offline_route


def test_route_uses_isochrones_network_and_returns_geojson_linestring(monkeypatch: pytest.MonkeyPatch):
    # 3-node L shape: (105.800, 21.020) -> (105.801, 21.020) -> (105.801, 21.021)
    data = (
        np.array(
            [
                [1058000000, 210200000, 1058010000, 210200000],
                [1058010000, 210200000, 1058010000, 210210000],
            ],
            dtype=np.int32,
        ),
        np.array([[1, 2], [2, 3]], dtype=np.int64),
        np.array([[5, 5, 15, 15], [5, 5, 15, 15]], dtype=np.uint8),
    )
    monkeypatch.setattr(isochrones_svc, "network", lambda: ("2025-05-01", data))

    res = offline_route.route((105.800, 21.020), (105.801, 21.021), mode="walk")
    assert res["source"] == "osm_offline"
    assert res["snapshot"] == "2025-05-01"
    assert res["mode"] == "walk"
    assert res["distance_m"] == pytest.approx(214.7, abs=0.1)
    assert res["duration_s"] == pytest.approx(154.6, abs=0.2)
    assert res["origin_snap_m"] == 0.0
    assert res["destination_snap_m"] == 0.0
    assert res["snap_distances_m"] == {"origin": 0.0, "destination": 0.0}
    assert res["geometry"]["type"] == "LineString"
    assert res["geometry"]["coordinates"] == [
        [105.8, 21.02],
        [105.801, 21.02],
        [105.801, 21.021],
    ]
    assert res["note"]


def test_route_respects_oneway_split_detour_vs_bidirectional_walk(monkeypatch: pytest.MonkeyPatch):
    # Clockwise one-way motorbike loop (18 km/h); walk is bidirectional (5 km/h).
    data = (
        np.array(
            [
                [1058000000, 210200000, 1058040000, 210200000],
                [1058040000, 210200000, 1058040000, 210210000],
                [1058040000, 210210000, 1058000000, 210210000],
                [1058000000, 210210000, 1058000000, 210200000],
            ],
            dtype=np.int32,
        ),
        np.array([[1, 2], [2, 3], [3, 4], [4, 1]], dtype=np.int64),
        np.array(
            [
                [5, 5, 18, 0],
                [5, 5, 18, 0],
                [5, 5, 18, 0],
                [5, 5, 18, 0],
            ],
            dtype=np.uint8,
        ),
    )
    monkeypatch.setattr(isochrones_svc, "network", lambda: ("snap-1", data))

    walk_res = offline_route.route((105.803, 21.020), (105.801, 21.020), mode="walk")
    assert walk_res["distance_m"] == pytest.approx(207.9, abs=0.2)
    assert len(walk_res["geometry"]["coordinates"]) == 2

    moto_res = offline_route.route((105.803, 21.020), (105.801, 21.020), mode="motorbike")
    assert moto_res["distance_m"] > 800.0
    assert len(moto_res["geometry"]["coordinates"]) >= 5


def test_route_includes_snap_distances_and_rejects_far_snap(monkeypatch: pytest.MonkeyPatch):
    data = (
        np.array([[1058000000, 210200000, 1058040000, 210200000]], dtype=np.int32),
        np.array([[1, 2]], dtype=np.int64),
        np.array([[5, 5, 18, 18]], dtype=np.uint8),
    )
    monkeypatch.setattr(isochrones_svc, "network", lambda: ("snap-2", data))

    lat_30m = 21.020 + 30.0 / float(isochrones_svc.SCALE[1])
    res = offline_route.route((105.800, lat_30m), (105.802, 21.020), mode="walk")
    expected_road = 0.002 * float(isochrones_svc.SCALE[0])
    assert res["origin_snap_m"] == pytest.approx(30.0, abs=0.2)
    assert res["destination_snap_m"] == 0.0
    assert res["distance_m"] == pytest.approx(expected_road + 30.0, abs=0.3)
    assert res["duration_s"] == pytest.approx((expected_road + 30.0) / isochrones_svc.WALK_SPEED, abs=0.3)

    lat_150m = 21.020 + 150.0 / float(isochrones_svc.SCALE[1])
    with pytest.raises(HTTPException) as err:
        offline_route.route((105.800, lat_150m), (105.802, 21.020), mode="walk")
    assert err.value.status_code == 422


def test_route_rejects_disconnected_oneway_and_islands(monkeypatch: pytest.MonkeyPatch):
    oneway = (
        np.array([[1058000000, 210200000, 1058020000, 210200000]], dtype=np.int32),
        np.array([[1, 2]], dtype=np.int64),
        np.array([[0, 0, 18, 0]], dtype=np.uint8),
    )
    monkeypatch.setattr(isochrones_svc, "network", lambda: ("snap-3", oneway))
    with pytest.raises(HTTPException) as err_ow:
        offline_route.route((105.802, 21.020), (105.800, 21.020), mode="motorbike")
    assert err_ow.value.status_code == 422

    islands = (
        np.array(
            [
                [1058000000, 210200000, 1058010000, 210200000],
                [1058030000, 210200000, 1058040000, 210200000],
            ],
            dtype=np.int32,
        ),
        np.array([[1, 2], [3, 4]], dtype=np.int64),
        np.array([[5, 5, 18, 18], [5, 5, 18, 18]], dtype=np.uint8),
    )
    monkeypatch.setattr(isochrones_svc, "network", lambda: ("snap-4", islands))
    with pytest.raises(HTTPException) as err_island:
        offline_route.route((105.800, 21.020), (105.804, 21.020), mode="walk")
    assert err_island.value.status_code == 422


def test_route_leaves_an_isolated_fragment_for_the_connected_road(monkeypatch: pytest.MonkeyPatch):
    """Điểm đi sát một ngõ lẻ 50 m; đường chính dài hơn 1 km nằm cách 55 m thì vẫn phải ra tuyến."""
    net = (
        np.array(
            [
                [1058000000, 210200000, 1058150000, 210200000],
                [1058010000, 210205000, 1058015000, 210205000],
            ],
            dtype=np.int32,
        ),
        np.array([[1, 2], [3, 4]], dtype=np.int64),
        np.array([[5, 5, 18, 18], [5, 5, 18, 18]], dtype=np.uint8),
    )
    monkeypatch.setattr(isochrones_svc, "network", lambda: ("snap-5", net))
    out = offline_route.route((105.8012, 21.0205), (105.805, 21.020), mode="walk")
    assert out["origin_snap_m"] == pytest.approx(55, abs=1)
    assert out["distance_m"] == pytest.approx(395 + 55, abs=3)
    # Hai điểm cùng trên ngõ lẻ thì vẫn đi trong ngõ, không vòng ra đường chính
    inside = offline_route.route((105.8011, 21.0205), (105.8014, 21.0205), mode="walk")
    assert inside["origin_snap_m"] == pytest.approx(0, abs=0.1) and inside["distance_m"] < 40


@pytest.mark.parametrize(
    ("origin", "dest", "mode"),
    [
        ((105.800, 21.020), (105.860, 21.020), "walk"),  # > 5 km straight line
        ((106.700, 10.770), (106.701, 10.771), "walk"),  # outside Hanoi bbox
        ((105.800, 21.020), (105.801, 21.020), "car"),  # invalid mode
        ((float("nan"), 21.020), (105.801, 21.020), "walk"),
    ],
)
def test_route_rejects_too_far_outside_hanoi_and_invalid_inputs(
    monkeypatch: pytest.MonkeyPatch,
    origin: tuple[float, float],
    dest: tuple[float, float],
    mode: str,
):
    monkeypatch.setattr(isochrones_svc, "network", lambda: pytest.fail("should not load network"))
    with pytest.raises(HTTPException) as err:
        offline_route.route(origin, dest, mode=mode)  # type: ignore[arg-type]
    assert err.value.status_code == 422


def test_route_same_point_returns_valid_linestring(monkeypatch: pytest.MonkeyPatch):
    data = (
        np.array([[1058000000, 210200000, 1058020000, 210200000]], dtype=np.int32),
        np.array([[1, 2]], dtype=np.int64),
        np.array([[5, 5, 18, 18]], dtype=np.uint8),
    )
    monkeypatch.setattr(isochrones_svc, "network", lambda: ("snap-5", data))

    res = offline_route.route((105.801, 21.020), (105.801, 21.020), mode="walk")
    assert res["source"] == "osm_offline"
    assert res["distance_m"] == 0.0
    assert res["duration_s"] == 0.0
    assert res["geometry"]["type"] == "LineString"
    assert len(res["geometry"]["coordinates"]) == 2
