from dataclasses import replace

from shapely import LineString, box

from pipelines.location_corridors import bracket, locality_name, segment
from pipelines.location_match import Pin, Site
from pipelines.location_sources import index_pins


class Area:
    def accepts(self, site, p):
        return p.ward == "00166"


def test_corridor_requires_compact_geometry():
    area = box(105, 20, 106, 22)
    line = LineString([(105.8, 21), (105.802, 21)])
    assert segment([line], area)
    assert not segment([line], box(106, 21, 107, 22))
    assert not segment([line, LineString([(105.803, 21), (105.804, 21)])], area)
    assert not segment([LineString([(105.8, 21), (105.81, 21)])], area)
    assert not segment([LineString([(105.8, 21), (105.80001, 21)])], area)


def test_estimate_requires_two_distinct_neighbors():
    site = Site("a", "Tên", "20 Phố Trần Thái Tông")
    left = Pin("one", "address", "", "18 Trần Thái Tông", "00166", (105.8, 21), 0.9, "test", "test")
    right = replace(left, rid="two", address="22 Trần Thái Tông", xy=(105.8004, 21))
    result = bracket(site, Area(), index_pins([left, right]))
    assert result and result.layer == "bracket" and result.score < 0.5
    assert not bracket(site, Area(), index_pins([left]))
    for p in (
        replace(right, rid="one"),
        replace(right, ward="00165"),
        replace(right, xy=(105.802, 21)),
        replace(right, address="21 Trần Thái Tông"),
        replace(right, address="22 Cầu Giấy"),
    ):
        assert bracket(site, Area(), index_pins([left, p])) is None
    assert not bracket(
        site, Area(), index_pins([left, right, replace(right, rid="other", xy=(105.8008, 21))])
    )


def test_specific_village_name():
    assert locality_name("thôn Yên Nội") == "yên nội"
    assert not locality_name("Thôn 1")
    assert not locality_name("Thôn Đông")
    assert locality_name("Thôn Yên Nội") != locality_name("Thôn Yen Noi")
