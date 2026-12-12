from shapely.geometry import MultiPolygon

from pipelines.extract.population import parse_population
from pipelines.transform.osm import categorize, parse_boundaries, parse_pois, relation_to_multipolygon


def way(coords, role="outer"):
    return {"type": "way", "role": role, "geometry": [{"lon": x, "lat": y} for x, y in coords]}


SQUARE = [(105.78, 21.02), (105.79, 21.02), (105.79, 21.03), (105.78, 21.03), (105.78, 21.02)]


def test_relation_split_into_several_ways_becomes_multipolygon():
    rel = {"members": [way(SQUARE[:3]), way(SQUARE[2:])]}
    g = relation_to_multipolygon(rel)
    assert isinstance(g, MultiPolygon)
    assert abs(g.area - 0.0001) < 1e-9


def test_relation_inner_ring_is_hole():
    hole = [(105.783, 21.023), (105.786, 21.023), (105.786, 21.026), (105.783, 21.026), (105.783, 21.023)]
    g = relation_to_multipolygon({"members": [way(SQUARE), way(hole, "inner")]})
    assert g is not None and g.area < 0.0001


def test_parse_boundaries_keeps_only_areas_inside_bbox():
    data = {
        "elements": [
            {
                "type": "relation",
                "id": 1,
                "tags": {"name": "Phường A", "name:vi": "Phường Á"},
                "members": [way(SQUARE)],
            },
            {
                "type": "relation",
                "id": 2,
                "tags": {"name": "Xa"},
                "members": [way([(x + 1, y) for x, y in SQUARE])],
            },
        ]
    }
    out = parse_boundaries(data, (21.0, 105.7, 21.1, 105.8))
    assert [u["geo_code"] for u in out] == ["OSM-R1"]
    assert out[0]["name"] == "Phường Á"


def test_categorize():
    assert categorize({"amenity": "cafe"}) == "cafe"
    assert categorize({"amenity": "university"}) == "education"
    assert categorize({"office": "company"}) == "office"
    assert categorize({"highway": "bus_stop"}) == "transit"
    assert categorize({"railway": "halt"}) == "transit"
    assert categorize({"shop": "bakery"}) is None


def test_parse_pois_uses_center_for_ways():
    data = {
        "elements": [
            {"type": "node", "id": 1, "lat": 21.0, "lon": 105.8, "tags": {"amenity": "cafe", "name": "A"}},
            {"type": "way", "id": 2, "center": {"lat": 21.1, "lon": 105.9}, "tags": {"amenity": "school"}},
            {"type": "node", "id": 3, "lat": 21.0, "lon": 105.8, "tags": {"shop": "x"}},
        ]
    }
    assert parse_pois(data) == {
        "node/1": ("A", "cafe", 105.8, 21.0),
        "way/2": (None, "education", 105.9, 21.1),
    }


def test_parse_population_accepts_vietnamese_separators():
    assert parse_population("74.516") == 74516
    assert parse_population("74,516") == 74516
    assert parse_population(" ") is None
    assert parse_population(None) is None
