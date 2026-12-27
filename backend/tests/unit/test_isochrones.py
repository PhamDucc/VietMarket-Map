import numpy as np
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from shapely.geometry import shape

from app.api.v1.endpoints.isochrones import IsochroneRequest
from app.services.isochrones import arrivals, bands, reached, read_graph
from pipelines.hanoi_network import passable, speeds


def test_access_and_direction():
    road = {"highway": "residential", "oneway": "yes"}
    assert speeds(road, False) == (15, 0)
    assert speeds(road, True) == (5, 5)
    assert speeds(road | {"oneway": "-1"}, False) == (0, 15)
    assert speeds(road | {"motorcycle": "no"}, False) == (0, 0)
    assert speeds(road | {"oneway:foot": "-1"}, True) == (0, 5)
    assert speeds(road | {"access": "private"}, True) == (0, 0)
    assert speeds(road | {"access": "no", "foot": "yes"}, True) == (5, 5)
    assert speeds({"highway": "motorway"}, True) == (0, 0)
    assert speeds({"highway": "steps"}, False) == (0, 0)
    assert speeds({"highway": "primary", "junction": "roundabout", "maxspeed": "12"}, False) == (12, 0)
    assert not passable({"barrier": "bollard"}, False)
    assert passable({"barrier": "bollard"}, True)


def test_disconnected_overpass_and_partial_link():
    # A geometric crossing has no shared OSM node. Only 50 m of the last edge is reachable.
    points = np.array(
        [[[0.0, 0.0], [100.0, 0.0]], [[100.0, 0.0], [300.0, 0.0]], [[50.0, -40.0], [50.0, 40.0]]]
    )
    nodes = np.array([[1, 2], [2, 3], [4, 5]])
    runs = arrivals(points, nodes, np.full((3, 2), 18), 60)
    lines, m = reached(*runs[:4], 30)
    assert m == pytest.approx(150)
    assert np.max(lines[:, :, 0]) == pytest.approx(150)
    assert np.all(lines[:, :, 1] == 0)
    assert reached(*runs[:4], 60)[1] == pytest.approx(300)


def test_start_skips_isolated_fragment_when_a_connected_road_is_near():
    fragment, road = [[-20.0, 5.0], [20.0, 5.0]], [[-600.0, -40.0], [600.0, -40.0]]
    nodes, rates = np.array([[1, 2], [3, 4]]), np.full((2, 2), 5)
    runs = arrivals(np.array([fragment, road]), nodes, rates, 300)
    assert runs[4] == pytest.approx(40)
    assert reached(*runs[:4], 300)[1] > 500
    # Đường chính xa hơn 100 m thì đành tính trên mảnh gần nhất
    far = arrivals(np.array([fragment, [[-600.0, -140.0], [600.0, -140.0]]]), nodes, rates, 300)
    assert far[4] == pytest.approx(5)


def test_virtual_start_on_one_way_pays_connector():
    line = np.array([[[-100.0, 25.0], [300.0, 25.0]]])
    runs = arrivals(line, np.array([[8, 9]]), np.array([[18, 0]]), 60)
    lines, meters = reached(*runs[:4], 38)
    assert runs[4] == pytest.approx(25)
    assert meters == pytest.approx(100)
    assert lines[0, 0, 0] == pytest.approx(0)
    assert line[0, 0, 0] == -100


def test_no_snap_to_distant_edge():
    with pytest.raises(HTTPException) as error:
        arrivals(np.array([[[101.0, 0.0], [200.0, 0.0]]]), np.array([[9, 11]]), np.array([[5, 5]]), 900)
    assert error.value.status_code == 422


def test_geojson_and_graph_source(tmp_path):
    path = tmp_path / "net.npz"
    np.savez(
        path,
        version=1,
        snapshot="abc",
        coords=np.array([[1058000000, 210000000, 1058200000, 210000000]], dtype="int32"),
        nodes=np.array([[10, 11]], dtype="int64"),
        rates=np.array([[5, 5, 0, 0]], dtype="uint8"),
    )
    with pytest.raises(ValueError):
        read_graph(path, 0, "def")
    data = read_graph(path, 0, "abc")
    result = bands(data, 105.8, 21, "walk", [15, 5, 10])
    zones = result["bands"]
    assert [z["minutes"] for z in zones] == [5, 10, 15]
    a, b, c = [shape(z["geometry"]) for z in zones]
    assert c.is_valid and c.covers(b) and b.covers(a)
    assert zones[-1]["road_length_m"] == 1250
    with pytest.raises(HTTPException):
        bands(data, 105.8, 21, "motorbike", [15])


@pytest.mark.parametrize(
    "bad",
    [
        {"mode": "drive"},
        {"minutes": []},
        {"minutes": [5, 5]},
        {"minutes": [30]},
        {"minutes": [5.0]},
        {"lat": True},
        {"lng": float("nan")},
        {"key": "x"},
    ],
)
def test_request_validation(bad):
    with pytest.raises(ValidationError):
        IsochroneRequest.model_validate({"lng": 105.8, "lat": 21.0} | bad)
