from collections import defaultdict
from types import SimpleNamespace

import shapely as sh

from pipelines.house_brackets import along_road
from pipelines.location_keys import Address
from pipelines.location_match import Pin, Site
from pipelines.registry_recovery import Recovery, explicit_number, recover_missing, route_hint


def test_number_never_inferred_from_parcel_or_lane():
    assert explicit_number("2 Tòa nhà Văn phòng số 90 Phố Phan Đình Phùng") == Address(
        "90", "", "", "phan dinh phung"
    )
    assert explicit_number("101 Phố Huế") == Address("101", "", "", "hue")
    for text in ("131 TDP số 3 Mễ Trì Hạ", "15/4 Nguyễn Trãi", "15-18 Phố Huế", "12345 Nguyễn Trãi"):
        assert not explicit_number(text)
    for prefix in (
        "Ki-ốt",
        "Kiot",
        "Phòng",
        "Tầng 2, phòng",
        "Lô",
        "Liền kề",
        "Căn hộ",
        "Biệt thự",
        "Gian hàng",
        "Quầy",
    ):
        assert explicit_number(f"{prefix} số 8 Phố Huế") is None
    assert explicit_number("Phòng số 109, Tòa nhà Lotte, số 272 đường Võ Chí Công").house == "272"
    assert not route_hint("Ô số 1 Bắc Linh Đàm", {("", "bac linh dam"): []})
    names = {("", "nguyen trai"): []}
    assert route_hint("15/4 đường Nguyễn Trãi", names) == (("", "nguyen trai"), True)
    assert route_hint("15 đường A phố Nguyễn Trãi", names) is None
    assert route_hint("15 đường Nguyễn Trãi", {}) is None


def point(x, y=21):
    return Pin(str(x), "osm", "A", "8 Phố Huế", "01", (x, y), 0.8, "OSM", "ODbL")


def mock_roads():
    geo = SimpleNamespace(bound=lambda d: True, accepts=lambda s, p: True)
    return SimpleNamespace(lines={("", "hue"): []}, geo=geo)


def evidence():
    e = SimpleNamespace(numbers=defaultdict(list), routes=defaultdict(list), local=lambda s, ps: ps)
    return e


def test_disagreement_is_not_replaced_by_a_street_guess():
    k = Address("8", "", "", "hue")
    site = Site("A", "A", "8 Phố Huế, Phường Phố Huế, Quận Hai Bà Trưng")
    e = evidence()
    engine = Recovery(mock_roads(), e, {k: [point(105.8)]}, [])
    assert engine.find(site)[0] == "precise"
    e.numbers[k].append(point(105.81))
    assert engine.find(site) is None


def test_two_carriageways_require_a_unique_supported_path():
    roads = mock_roads()
    e = evidence()
    e.geo = roads.geo
    site = Site("B", "B", "10 Phố Huế")
    k = Address("10", "", "", "hue")
    e.numbers[k._replace(house="8")] = [point(105.8)]
    e.numbers[k._replace(house="12")] = [point(105.8004)]

    def way(y):
        return sh.LineString([(105.7999, y), (105.8005, y)])

    roads.lines["", "hue"] = [("a", way(21)), ("b", way(21.0005))]
    assert along_road(site, k, roads, e, split=True)[0] == "linear"
    roads.lines["", "hue"].append(("c", way(21.0001)))
    assert along_road(site, k, roads, e, split=True) is None


def test_skip_live_recovered_held_and_duplicate_ids():
    run = SimpleNamespace(
        sites=dict.fromkeys("abcd"),
        live={"a": {"lop": "C"}},
        new={"b": None},
        audit={"c": None},
        held={"d": None},
        inputs={},
    )
    recover_missing(run, mock_roads(), evidence(), {})
    assert run.inputs["recovered"] == 0
