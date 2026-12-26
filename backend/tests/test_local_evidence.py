from types import SimpleNamespace

from shapely.geometry import LineString

from pipelines.address_resolution import resolve
from pipelines.address_variants import named_route, normalized
from pipelines.coverage_split import partition
from pipelines.house_brackets import along_road
from pipelines.local_access import anchor
from pipelines.location_match import Pin, Site
from pipelines.spatial_evidence import tight


def pin(n, x, ward="W"):
    return Pin(str(n), "osm", "", f"{n} Tây Sơn", ward, (x, 21), 0.8, "OSM", "ODbL")


def test_separate_queue():
    s = Site("1", "", "12 Tây Sơn")
    run = SimpleNamespace(
        sites=dict(a=s, b=s, c=s, d=s, e=Site("2", "", "")),
        live={"a"},
        new=set(),
        held={"b"},
        audit={"b", "c"},
    )
    assert partition(run) == dict(mapped=1, review=1, repeat=1, searchable=1, missing=1)


def test_unsafe_routes():
    assert named_route("Tổ dân phố Đức Diễn, Phường Phúc Diễn") is None
    assert normalized("12/14 Tây Sơn") is None
    assert normalized("12-14 Tây Sơn") is None
    assert normalized("Số 12, đường Tây Sơn") == normalized("12 Tây Sơn")


def test_conflicting_address():
    site = Site("1", "", "12 Tây Sơn")
    k = normalized(site.address)
    pins = [pin(12, 105.8), pin(12, 105.802)]
    evidence = SimpleNamespace(numbers={k: pins}, local=lambda _, p: p)
    assert resolve(site, None, evidence) is None
    assert tight([pins[0], pin(12, 105.8, "Z")], 25) is None
    pins.pop()
    assert resolve(site, None, evidence)[0] == "precise"
    assert resolve(site, None, evidence, pin(12, 105.81)) is None


def test_interpolate_and_reject_cross_ward():
    site = Site("1", "", "12 Tây Sơn")
    k = normalized(site.address)
    a, b = pin(10, 105.8), pin(14, 105.8006)
    numbers = {normalized(p.address): [p] for p in (a, b)}
    evidence = SimpleNamespace(
        numbers=numbers, local=lambda _, p: p, geo=SimpleNamespace(accepts=lambda *_: True)
    )
    roads = SimpleNamespace(lines={("", k.street): [("way", LineString([a.xy, b.xy]))]})
    assert anchor(site, k, evidence)[0] == "sequence"
    method, p, _ = along_road(site, k, roads, evidence)
    assert method == "linear" and abs(p.xy[0] - 105.8003) < 1e-7
    numbers[normalized(b.address)] = [pin(14, 105.8006, "Z")]
    assert along_road(site, k, roads, evidence) is None
    assert anchor(site, k, evidence) is None
