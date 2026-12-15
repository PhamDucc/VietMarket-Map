"""Hình học tuyến, loại đường và bằng chứng nguồn của parser đường chính."""

import pytest

from pipelines.transform.roads import MAIN_HIGHWAYS, normalize_line, parse_roads


def way(way_id=1, highway="primary", coords=None):
    return {
        "type": "way",
        "id": way_id,
        "tags": {"highway": highway, "name": "Tên gốc", "name:vi": "Tên Việt"},
        "geometry": [
            {"lon": x, "lat": y} for x, y in (coords if coords is not None else [(105, 21), (105.01, 21)])
        ],
    }


def test_supported_tags_full_geometry_and_timestamp():
    elements = [way(i, tag) for i, tag in enumerate(sorted(MAIN_HIGHWAYS), 1)]
    elements[0]["timestamp"] = "2025-07-01T12:30:00Z"
    elements += [
        way(10, "residential"),
        way(11, "motorway"),
        {"type": "node", "id": 12, "tags": {"highway": "primary"}},
    ]
    roads = parse_roads({"elements": elements})
    assert len(roads) == 6 and all(r.geom.geom_type == "MultiLineString" for r in roads)
    assert roads[0].name == "Tên Việt" and str(roads[0].observed_at) == "2025-07-01"
    assert all(r.observed_at is None for r in roads[1:])


@pytest.mark.parametrize(
    "coords",
    [[], [(105, 21)], [(105, 21), (105, 21)], [(21, 105), (21.01, 105)], [(105, 21), (float("nan"), 21)]],
)
def test_bad_geometry_rejects_batch(coords):
    with pytest.raises(ValueError):
        parse_roads({"elements": [way(coords=coords)]})


def test_duplicates_and_partial_overpass_are_rejected():
    with pytest.raises(ValueError, match="Trùng"):
        parse_roads({"elements": [way(), way()]})
    with pytest.raises(ValueError, match="remark"):
        parse_roads({"elements": [], "remark": "runtime error: timeout"})
    with pytest.raises(ValueError):
        parse_roads({"elements": [{**way(), "timestamp": "ngày không hợp lệ"}]})


def test_normalize_multiline_preserves_parts():
    geom = normalize_line(
        {"type": "MultiLineString", "coordinates": [[[105, 21], [105.01, 21]], [[105.02, 21], [105.03, 21]]]}
    )
    assert len(geom.geoms) == 2
