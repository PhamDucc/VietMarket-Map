from dataclasses import replace

from pipelines.location_duplicates import representatives, siblings
from pipelines.location_match import Pin, Site
from pipelines.location_review import canonical, corroborated


def test_canonical_is_not_a_new_site():
    sites = {s: Site(s, "Công ty An Minh", "7 Bưởi, Phường A, Quận B") for s in ("1", "2")}
    groups = siblings(sites)
    assert canonical("2", sites, {"1"}, groups, set()) == "1"
    assert canonical("2", sites, set(), groups, representatives(sites, set(), groups)) == "1"
    sites["1"] = replace(sites["1"], registration="111")
    sites["2"] = replace(sites["2"], registration="222")
    assert not canonical("2", sites, {"1"}, groups, set())


def test_only_one_supported_cluster():
    site = Site("1", "Cty A", "Số 12 Quang Trung, Phường A, Quận B")
    a = Pin("a", "osm_house", "", "12 Quang Trung", "00123", (105.8, 21), 0.82, "OSM", "ODbL")
    b = replace(a, rid="b", layer="address", xy=(105.8001, 21), source="Overture Maps (meta)")
    c = replace(a, rid="c", xy=(105.81, 21))
    d = replace(b, rid="d", xy=(105.8101, 21))
    assert corroborated(site, [a, b, c]) == (a, ["a", "b"])
    for group in (
        [a, b, c, d],
        [a, b, replace(c, ward="00124")],
        [a, replace(b, score=0.4)],
        [a, replace(b, xy=a.xy)],
        [b, d],
        [a, c],
        [a, replace(b, address="12A Quang Trung")],
    ):
        assert not corroborated(site, group)
