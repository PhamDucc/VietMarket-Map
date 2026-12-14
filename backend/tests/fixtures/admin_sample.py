"""Hình học tổng hợp để test; không phải ranh giới thật."""

from shapely.geometry import box, mapping

from pipelines.extract.admin_boundaries import read_catalog


def admin_sample():
    catalog = read_catalog()
    provinces = []
    for i, row in enumerate(r for r in catalog if r["level"] == "tinh"):
        x, y = (105, 21) if row["geo_code"] == "01" else (101 + i % 7, 10 + i // 7)
        provinces.append(
            {
                "type": "Feature",
                "properties": {"@id": row["osm_id"], "name": row["name"], "admin_level": "4"},
                "geometry": mapping(box(x, y, x + 0.9, y + 0.9)),
            }
        )
    ward = next(r for r in catalog if r["geo_code"] == "00166")
    return (
        catalog,
        {"type": "FeatureCollection", "features": provinces},
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"@id": ward["osm_id"], "name": ward["name"], "admin_level": "6"},
                    "geometry": mapping(box(105.1, 21.1, 105.12, 21.12)),
                }
            ],
        },
    )
