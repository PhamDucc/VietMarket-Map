"""Chuẩn hóa đường OSM; lỗi hình học làm từ chối batch thay vì giả định đã phủ đủ."""

import datetime
import math
from dataclasses import dataclass
from typing import Any

from shapely.errors import GEOSException
from shapely.geometry import MultiLineString, shape

MAIN_HIGHWAYS = frozenset(
    {"primary", "secondary", "tertiary", "primary_link", "secondary_link", "tertiary_link"}
)


@dataclass(frozen=True)
class Road:
    osm_id: str
    name: str | None
    highway: str
    geom: MultiLineString
    observed_at: datetime.date | None


def normalize_line(geometry: dict[str, Any]) -> MultiLineString:
    if geometry.get("type") not in ("LineString", "MultiLineString"):
        raise ValueError("Đường cần LineString hoặc MultiLineString, không dùng out center.")
    parts = [geometry.get("coordinates")] if geometry["type"] == "LineString" else geometry.get("coordinates")
    try:
        if not parts:
            raise ValueError("Tuyến rỗng.")
        for part in parts:
            if not part or len(part) < 2:
                raise ValueError("Mỗi phần tuyến cần ít nhất hai điểm.")
            for coord in part:
                if len(coord) != 2 or not all(math.isfinite(v) for v in coord):
                    raise ValueError("Cần tọa độ 2D hữu hạn.")
                x, y = coord
                if not (-180 <= x <= 180 and -90 <= y <= 90):
                    raise ValueError("Tọa độ ngoài miền kinh/vĩ độ hoặc bị đảo thứ tự.")
    except TypeError as error:
        raise ValueError("Cấu trúc tọa độ tuyến không hợp lệ.") from error
    try:
        geom = shape(geometry)
    except (TypeError, ValueError, KeyError, GEOSException) as error:
        raise ValueError("Không đọc được tọa độ tuyến.") from error
    if geom.geom_type == "LineString":
        geom = MultiLineString([geom]) if not geom.is_empty else MultiLineString([])
    if geom.is_empty or not geom.is_valid or geom.length <= 0:
        raise ValueError("Tuyến rỗng, không hợp lệ hoặc không có chiều dài.")
    for part in geom.geoms:
        if part.length <= 0:
            raise ValueError("Tuyến có phần không có chiều dài.")
    return geom


def parse_roads(data: dict[str, Any]) -> list[Road]:
    if data.get("remark") or not isinstance(data.get("elements"), list):
        raise ValueError("Overpass thiếu elements hoặc có remark; không nhận batch đường.")
    roads = []
    seen = set()
    for element in data["elements"]:
        tags = element.get("tags", {})
        highway = tags.get("highway")
        if element.get("type") != "way" or highway not in MAIN_HIGHWAYS:
            continue
        way_id = element.get("id")
        if not isinstance(way_id, int) or isinstance(way_id, bool) or way_id <= 0:
            raise ValueError("Way thiếu ID số nguyên dương.")
        osm_id = f"way/{way_id}"
        if osm_id in seen:
            raise ValueError(f"Trùng osm_id trong batch: {osm_id}")
        seen.add(osm_id)
        try:
            coords = [[p["lon"], p["lat"]] for p in element.get("geometry", [])]
            geom = normalize_line({"type": "LineString", "coordinates": coords})
            timestamp = element.get("timestamp")
            observed = (
                datetime.datetime.fromisoformat(timestamp.replace("Z", "+00:00")).date()
                if timestamp
                else None
            )
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            raise ValueError(f"{osm_id}: hình hoặc timestamp không hợp lệ: {error}") from error
        roads.append(Road(osm_id, tags.get("name:vi") or tags.get("name"), highway, geom, observed))
    return roads
