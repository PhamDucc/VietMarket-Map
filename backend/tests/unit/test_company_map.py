import pytest

from pipelines.company_map import checked


def test_validate_map_observation():
    base = dict(
        ward_code="12345",
        tier="A",
        method="house_number",
        osm_ids=["node/1"],
        reason="khop_so_duong_gan_tuyen_hai_ranh",
        attribution="OSM",
        label="Test",
        wkt="POINT (105.8 21)",
        historic_id=10,
        street_id=1,
        distance_m=10,
    )
    assert checked(base)[0] == "A"
    for invalid in (
        {"tier": "V"},
        {"method": "street"},
        {"distance_m": 61},
        {"distance_m": float("nan")},
        {"ward_code": None},
        {"wkt": "POINT (21 105.8)"},
        {"wkt": "POINT EMPTY"},
        {"osm_ids": ["invalid"]},
        {"historic_id": None},
        {"tier": "I", "method": "interpolation", "span_m": 12},
        {"tier": "R", "method": "street"},
    ):
        with pytest.raises(ValueError):
            checked(base | invalid)
