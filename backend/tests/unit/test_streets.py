import pytest

from app.services.pois import BadRequest, parse_bbox
from pipelines.streetmap import request_text, road_rows
from pipelines.transform.osm import categorize


def test_road_segments():
    way = {
        "type": "way",
        "id": 42,
        "tags": {"highway": "service", "service": "alley"},
        "geometry": [{"lat": 21, "lon": 105}, {"lat": 21, "lon": 106}],
    }
    rows = road_rows({"elements": [way, way]})
    assert len(rows) == 1 and rows[0][6] == "alley"
    assert "out geom" in request_text("roads", (21, 105, 21.1, 105.2))
    assert categorize({"cuisine": "bubble_tea"}) == "cafe"
    assert categorize({"shop": "tea"}) == "retail"


@pytest.mark.parametrize("invalid", ["nan,20,106,21", "21,105,22,106", "106,20,105,21"])
def test_invalid_map_bounds(invalid):
    with pytest.raises(BadRequest):
        parse_bbox(invalid)
