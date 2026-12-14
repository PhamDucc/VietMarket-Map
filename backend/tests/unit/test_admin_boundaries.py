"""Mapping chặt chẽ, giữ mã chuỗi và phát hiện lỗi nguồn trước khi nạp."""

import json

import pytest
from shapely.geometry import shape

from pipelines.extract.admin_boundaries import read_geojson
from pipelines.transform.admin_boundaries import transform
from tests.fixtures.admin_sample import admin_sample


def test_catalog_mapping_union_and_labels():
    catalog, provinces, ward = admin_sample()
    provinces["features"][0]["properties"]["name"] = "Tỉnh Hà Nội"
    provinces["features"].append({"geometry": {"type": "Point", "coordinates": [105, 21]}})
    rows, audit = transform(catalog, provinces, ward)
    assert len(rows) == 36 and len(audit) == 35
    assert rows[0]["geo_code"] == "VN"
    nation = shape(rows[0]["geom"])
    assert all(nation.covers(shape(r["geom"])) for r in rows if r["level"] == "tinh")
    assert next(r for r in rows if r["geo_code"] == "00166")["parent_code"] == "01"
    assert audit[0]["name_difference"]


@pytest.mark.parametrize("error", ["duplicate", "missing", "name", "coordinate", "level"])
def test_rejects_ambiguous_or_bad_source(error):
    catalog, provinces, ward = admin_sample()
    feature = provinces["features"][0]
    if error == "duplicate":
        provinces["features"].append(feature)
    elif error == "missing":
        provinces["features"].pop()
    elif error == "name":
        feature["properties"]["name"] = "Không khớp"
    elif error == "level":
        feature["properties"]["admin_level"] = "8"
    else:
        feature["geometry"]["coordinates"] = [[[21, 105], [22, 105], [22, 106], [21, 105]]]
    with pytest.raises(ValueError):
        transform(catalog, provinces, ward)


def test_invalid_geometry_requires_explicit_repair():
    catalog, provinces, ward = admin_sample()
    ward["features"][0]["geometry"]["coordinates"] = [
        [[105.1, 21.1], [105.12, 21.12], [105.1, 21.12], [105.12, 21.1], [105.1, 21.1]]
    ]
    with pytest.raises(ValueError, match="repair-invalid"):
        transform(catalog, provinces, ward)
    rows, audit = transform(catalog, provinces, ward, repair_invalid=True)
    assert audit[-1]["repaired"] and shape(rows[-1]["geom"]).is_valid


def test_rejects_unknown_crs(tmp_path):
    path = tmp_path / "test.geojson"
    path.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": [], "crs": {"properties": {"name": "EPSG:32648"}}}
        )
    )
    with pytest.raises(ValueError, match="CRS"):
        read_geojson(path)
