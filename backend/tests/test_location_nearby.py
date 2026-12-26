from dataclasses import replace
from types import SimpleNamespace

from shapely.geometry import LineString

from pipelines.location_keys import parse
from pipelines.location_match import Pin, Site
from pipelines.location_nearby import explicit_key, fallback, junction, nearby


def roads():
    return SimpleNamespace(
        lines={
            ("", "minh khai"): [("main", LineString([(105, 21), (105.01, 21)]))],
            ("19", "minh khai"): [("lane", LineString([(105, 21), (105, 21.001)]))],
        },
        geo=SimpleNamespace(ward=lambda xy: "00166", accepts=lambda site, p: p.ward == "00166"),
        lookup=lambda *args: None,
    )


def test_address_preserves_ambiguity():
    assert explicit_key("Tầng 5 số 45 phố Trung Kính") == parse("45 Trung Kính")
    assert explicit_key("Tòa nhà Lotus, số 54 đường Liễu Giai") == parse("54 Liễu Giai")
    for item in ("1/24 phố Huế", "22-24 Trần Phú", "Lô 7 Minh Khai", "Thửa 7 Minh Khai"):
        assert explicit_key(item) is None


def test_junction_requires_unique_intersection_and_correct_ward():
    s = Site("id", "Company", "1 ngõ 19 Minh Khai")
    c = roads()
    ref = junction(s, "19", "minh khai", c)
    assert ref.xy == (105, 21) and ref.layer == "junction"
    c.lines["19", "minh khai"].append(("other", LineString([(105.009, 21), (105.009, 21.001)])))
    assert junction(s, "19", "minh khai", c) is None
    c = roads()
    c.geo.accepts = lambda *_: False
    assert junction(s, "19", "minh khai", c) is None


def test_neighbour_not_house_or_approval():
    s = Site("id", "Company", "15 Minh Khai")
    p = Pin("a", "address", "a", "17 Minh Khai", "00166", (105, 21), 0.8, "source", "license")
    c = roads()
    assert nearby(s, s.key, {parse("16 Minh Khai"): [p]}, c) is None
    index = {parse(p.address): [p]}
    result = nearby(s, s.key, index, c)
    assert result.layer == "nearby" and result.address == p.address
    index[parse(p.address)].append(replace(p, xy=(105.007, 21)))
    assert nearby(s, s.key, index, c) is None
    assert nearby(s, s.key, {parse(p.address): [replace(p, xy=(105, 21.01))]}, c) is None
    prior = {(s.key, s.district): [replace(p, address=s.address)]}
    assert fallback(s, {}, c, prior, {"a": {"lop": "B"}}) is None
    assert fallback(s, {}, c, prior, {"a": {"lop": "V"}}).layer == "shared"
