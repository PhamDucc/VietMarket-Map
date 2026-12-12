import pytest
from pydantic import ValidationError

from app.schemas.survey import PolygonGeometry
from app.services.pois import BadRequest, parse_bbox, parse_categories


def test_polygon_needs_three_vertices():
    ok = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}
    assert PolygonGeometry.model_validate(ok).type == "Polygon"
    with pytest.raises(ValidationError):
        PolygonGeometry.model_validate({"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [0, 0]]]})
    with pytest.raises(ValidationError):
        PolygonGeometry.model_validate({"type": "Point", "coordinates": [0, 0]})


def test_parse_bbox_and_categories():
    assert parse_bbox("105.7,21.0,105.8,21.1") == (105.7, 21.0, 105.8, 21.1)
    assert parse_bbox(None) is None
    with pytest.raises(BadRequest):
        parse_bbox("1,2,3")
    assert parse_categories("cafe,unknown,transit") == ["cafe", "transit"]
    assert parse_categories(None) is None
