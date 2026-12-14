"""Đối chiếu mã danh mục với relation OSM; không suy mã từ ISO 3166-2."""

import re
import unicodedata
from typing import Any

from shapely import make_valid
from shapely.geometry import MultiPolygon, mapping, shape
from shapely.ops import unary_union


def normalize_name(name: str) -> str:
    name = unicodedata.normalize("NFC", name).strip().casefold()
    return re.sub(r"^(thành phố|tỉnh|phường)\s+", "", name)


def transform(
    catalog: list[dict[str, str]],
    provinces: dict[str, Any],
    ward: dict[str, Any],
    *,
    repair_invalid: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    seen: set[str] = set()
    for collection, level in ((provinces, "tinh"), (ward, "xa_phuong")):
        candidates = {r["osm_id"]: r for r in catalog if r["level"] == level}
        for feature in collection["features"]:
            geom_json = feature.get("geometry") or {}
            if geom_json.get("type") == "Point":
                continue  # Điểm nhãn đi kèm ranh giới trong bản xuất Overpass.
            props = feature.get("properties", {})
            osm_id = props.get("@id") or feature.get("id")
            if osm_id not in candidates or osm_id in seen:
                raise ValueError(f"Relation không có mapping hoặc trùng: {osm_id}")
            row = candidates[osm_id]
            if normalize_name(props.get("name", "")) != normalize_name(row["name"]):
                raise ValueError(f"Tên relation không khớp danh mục: {osm_id}")
            if props.get("admin_level") != ("4" if level == "tinh" else "6"):
                raise ValueError(f"Sai admin_level: {osm_id}")
            geom = shape(geom_json)
            if geom.geom_type not in ("Polygon", "MultiPolygon") or geom.is_empty:
                raise ValueError(f"Hình rỗng hoặc không phải polygon: {osm_id}")
            west, south, east, north = geom.bounds
            if not (100 <= west <= east <= 118 and 5 <= south <= north <= 26):
                raise ValueError(f"Tọa độ bất thường/đảo kinh vĩ độ: {osm_id}")
            repaired = False
            if not geom.is_valid:
                if not repair_invalid:
                    raise ValueError(f"Hình không hợp lệ: {osm_id}; cần --repair-invalid và xem log.")
                geom = make_valid(geom)
                repaired = True
            if geom.is_empty or not geom.is_valid or geom.geom_type not in ("Polygon", "MultiPolygon"):
                raise ValueError(f"Không thể sửa thành polygon hợp lệ: {osm_id}")
            if geom.geom_type == "Polygon":
                geom = MultiPolygon([geom])
            seen.add(osm_id)
            audit.append(
                {
                    "geo_code": row["geo_code"],
                    "osm_id": osm_id,
                    "osm_name": props["name"],
                    "official_name": row["name"],
                    "repaired": repaired,
                    "parts": len(geom.geoms),
                    "name_difference": props["name"] != row["name"],
                }
            )
            rows.append({**row, "geom": mapping(geom)})
    if len(rows) != len(catalog):
        raise ValueError("Thiếu relation so với danh mục; không nạp một phần.")
    national = unary_union([shape(r["geom"]) for r in rows if r["level"] == "tinh"])
    if national.geom_type == "Polygon":
        national = MultiPolygon([national])
    if national.is_empty or not national.is_valid or national.geom_type != "MultiPolygon":
        raise ValueError("Hợp các tỉnh không tạo được MultiPolygon hợp lệ.")
    rows.insert(
        0,
        {
            "geo_code": "VN",
            "name": "Việt Nam",
            "level": "quoc_gia",
            "parent_code": None,
            "catalog_date": "2025-07-01",
            "osm_id": None,
            "geom": mapping(national),
        },
    )
    return rows, audit
