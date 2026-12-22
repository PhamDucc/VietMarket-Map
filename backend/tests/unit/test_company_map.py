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
        {"historic_id": -1},
        {"street_id": -5},
        {"tier": "B", "reason": "lech_ranh"},
        {"tier": "B", "reason": "xa_tuyen", "distance_m": 751},
        {
            "tier": "I",
            "method": "interpolation",
            "span_m": 150,
            "reason": "noi_suy_co_moc_ngo",
            "osm_ids": ["way/1", "node/2"],
        },
        {
            "tier": "I",
            "method": "interpolation",
            "span_m": 12,
            "reason": "noi_suy_cung_chan_le",
            "osm_ids": ["node/1", "node/1"],
        },
        {"tier": "I", "method": "interpolation", "span_m": 12},
        {"tier": "R", "method": "street"},
    ):
        with pytest.raises(ValueError):
            checked(base | invalid)
