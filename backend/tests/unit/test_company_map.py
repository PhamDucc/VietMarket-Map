import gzip
import json

import pytest

from pipelines.company_map import checked, records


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
        {"tier": "E", "method": "building_alias"},
        {"tier": "E", "method": "alley_number"},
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


def test_validate_extension_observation():
    base = dict(
        ward_code="12345",
        tier="E",
        method="building_alias",
        osm_ids=["way/10"],
        reason="khop_bi_danh_toa_nha",
        attribution="OSM",
        label="Test E",
        wkt="POINT (105.8 21.03)",
        street_id=7,
        distance_m=0,
        span_m=None,
    )
    assert checked(base, extension=True)[0] == "E"
    assert checked(base | {"method": "address_range", "distance_m": 60}, extension=True)[1] == "address_range"
    assert (
        checked(
            base
            | {
                "method": "extended_interpolation",
                "osm_ids": ["node/1", "node/2"],
                "span_m": 3,
                "distance_m": 12,
            },
            extension=True,
        )[9]
        == 3
    )
    assert (
        checked(
            base
            | {
                "method": "extended_interpolation",
                "osm_ids": ["node/1", "way/2"],
                "span_m": 260,
                "distance_m": 60,
            },
            extension=True,
        )[9]
        == 260
    )

    for invalid in (
        {"tier": "A", "method": "house_number"},
        {"method": "interpolation"},
        {"osm_ids": ["node/1", "node/2"]},
        {"method": "address_range", "span_m": 10},
        {"method": "building_alias", "span_m": 5},
        {"method": "extended_interpolation", "osm_ids": ["node/1"], "span_m": 20},
        {"method": "extended_interpolation", "osm_ids": ["node/1", "node/1"], "span_m": 20},
        {"method": "extended_interpolation", "osm_ids": ["node/1", "node/2", "node/3"], "span_m": 20},
        {"method": "extended_interpolation", "osm_ids": ["node/1", "node/2"], "span_m": None},
        {"method": "extended_interpolation", "osm_ids": ["node/1", "node/2"], "span_m": 2.9},
        {"method": "extended_interpolation", "osm_ids": ["node/1", "node/2"], "span_m": 260.1},
        {"distance_m": None},
        {"distance_m": -1},
        {"distance_m": 60.1},
        {"distance_m": float("nan")},
        {"distance_m": True},
        {"street_id": None},
        {"street_id": 0},
        {"street_id": -3},
        {"street_id": True},
        {"historic_id": 0},
        {"historic_id": -1},
        {"ward_code": None},
        {"ward_code": "   "},
        {"label": "   "},
        {"reason": ""},
        {"attribution": ""},
        {"wkt": "LINESTRING (105.8 21.02, 105.81 21.03)"},
        {"wkt": "POINT Z (105.8 21.03 5)"},
        {"wkt": "POINT EMPTY"},
        {"wkt": "POINT (106.7 10.77)"},
    ):
        with pytest.raises(ValueError):
            checked(base | invalid, extension=True)


def test_validate_alley_extension_methods():
    base = dict(
        ward_code="12345",
        tier="E",
        method="alley_number",
        osm_ids=["node/10"],
        reason="so_nha_ngo_da_chuan_hoa",
        attribution="OSM",
        label="Alley E",
        wkt="POINT (105.8 21.03)",
        street_id=10,
        historic_id=20,
        distance_m=0,
        span_m=None,
    )
    assert checked(base, extension=True)[1] == "alley_number"
    assert checked(base | {"distance_m": 25, "osm_ids": ["way/10"]}, extension=True)[8] == 25

    interp = base | {"method": "alley_interpolation", "osm_ids": ["node/1", "node/2"], "span_m": 3}
    assert checked(interp, extension=True)[9] == 3
    assert checked(interp | {"distance_m": 25, "span_m": 150}, extension=True)[9] == 150

    mouth = base | {"method": "alley_mouth_estimate", "osm_ids": ["way/1", "node/2"], "span_m": 3}
    assert checked(mouth, extension=True)[9] == 3
    assert checked(mouth | {"osm_ids": ["node/2", "way/1"], "span_m": 100}, extension=True)[9] == 100
    assert (
        checked(mouth | {"osm_ids": ["way/1", "way/2"], "distance_m": 25, "span_m": 100}, extension=True)[1]
        == "alley_mouth_estimate"
    )

    for invalid in (
        {"historic_id": None},
        {"historic_id": 0},
        {"historic_id": -1},
        {"historic_id": True},
        {"street_id": None},
        {"street_id": 0},
        {"street_id": -1},
        {"street_id": True},
        {"distance_m": 25.1},
        {"distance_m": 60},
        {"distance_m": -1},
        {"distance_m": None},
        {"distance_m": float("nan")},
        {"distance_m": True},
        {"osm_ids": ["node/1", "node/2"]},
        {"span_m": 5},
        {"method": "alley_interpolation", "osm_ids": ["node/1"], "span_m": 20},
        {"method": "alley_interpolation", "osm_ids": ["node/1", "node/1"], "span_m": 20},
        {"method": "alley_interpolation", "osm_ids": ["node/1", None], "span_m": 20},
        {"method": "alley_interpolation", "osm_ids": ["node/1", "node/2", "node/3"], "span_m": 20},
        {"method": "alley_interpolation", "osm_ids": ["node/1", "node/2"], "span_m": None},
        {"method": "alley_interpolation", "osm_ids": ["node/1", "node/2"], "span_m": 2.9},
        {"method": "alley_interpolation", "osm_ids": ["node/1", "node/2"], "span_m": 150.1},
        {"method": "alley_mouth_estimate", "osm_ids": ["node/1", "node/2"], "span_m": 20},
        {"method": "alley_mouth_estimate", "osm_ids": ["way/1"], "span_m": 20},
        {"method": "alley_mouth_estimate", "osm_ids": ["way/1", "way/1"], "span_m": 20},
        {"method": "alley_mouth_estimate", "osm_ids": ["way/1", "node/2", "node/3"], "span_m": 20},
        {"method": "alley_mouth_estimate", "osm_ids": ["way/1", "node/2"], "span_m": None},
        {"method": "alley_mouth_estimate", "osm_ids": ["way/1", "node/2"], "span_m": 2.9},
        {"method": "alley_mouth_estimate", "osm_ids": ["way/1", "node/2"], "span_m": 100.1},
    ):
        with pytest.raises(ValueError):
            checked(base | invalid, extension=True)


def test_extension_records_rejects_null_and_non_e(tmp_path):
    valid = {
        "site_id": "1",
        "ten": "Test",
        "dia_chi": "Pho Mau",
        "ma_so": "0000000001",
        "location": {
            "ward_code": "12345",
            "tier": "E",
            "method": "address_range",
            "osm_ids": ["node/1"],
            "reason": "khoang_so_nha",
            "attribution": "OSM",
            "label": "Test",
            "wkt": "POINT (105.8 21.03)",
            "street_id": 10,
            "distance_m": 20,
            "span_m": None,
        },
    }
    path = tmp_path / "ext.jsonl.gz"

    def write_lines(items):
        with gzip.open(path, "wt", encoding="utf-8") as out:
            for item in items:
                out.write(json.dumps(item) + "\n")

    write_lines([valid])
    rows = list(records(path, extension=True))
    assert len(rows) == 1 and rows[0][4] == "E"

    write_lines([valid | {"location": None}])
    with pytest.raises(ValueError):
        list(records(path, extension=True))

    write_lines([valid | {"location": valid["location"] | {"tier": "B", "method": "house_number"}}])
    with pytest.raises(ValueError):
        list(records(path, extension=True))
