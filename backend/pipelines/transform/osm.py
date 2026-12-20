"""Chuyển dữ liệu Overpass thành ranh giới đa giác và điểm đã phân loại."""

from typing import Any

from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union

from pipelines.extract.osm import Bbox


def relation_to_multipolygon(rel: dict[str, Any]) -> MultiPolygon | None:
    outer: list[LineString] = []
    inner: list[LineString] = []
    for m in rel.get("members", []):
        if m.get("type") != "way" or not m.get("geometry"):
            continue
        line = LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
        if len(line.coords) < 2:
            continue
        (inner if m.get("role") == "inner" else outer).append(line)
    if not outer:
        return None
    polys = list(polygonize(unary_union(outer)))
    if not polys:
        return None
    geom: BaseGeometry = unary_union(polys)
    if inner:
        holes = list(polygonize(unary_union(inner)))
        if holes:
            geom = geom.difference(unary_union(holes))
    geom = geom.buffer(0)
    if geom.is_empty:
        return None
    if isinstance(geom, Polygon):
        return MultiPolygon([geom])
    if isinstance(geom, MultiPolygon):
        return geom
    parts = [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon)]
    return MultiPolygon(parts) if parts else None


def parse_boundaries(data: dict[str, Any], bbox: Bbox) -> list[dict[str, Any]]:
    s, w, n, e = bbox
    out = []
    for el in data.get("elements", []):
        if el.get("type") != "relation":
            continue
        tags = el.get("tags", {})
        name = tags.get("name:vi") or tags.get("name")
        geom = relation_to_multipolygon(el)
        if not name or geom is None:
            continue
        c = geom.representative_point()
        if not (w <= c.x <= e and s <= c.y <= n):
            continue  # bỏ địa bàn chỉ chạm khung
        out.append({"geo_code": f"OSM-R{el['id']}", "name": name, "geom": geom})
    return out


def categorize(tags: dict[str, str]) -> str | None:
    amenity = tags.get("amenity")
    if amenity == "cafe" or set(tags.get("cuisine", "").split(";")) & {"bubble_tea", "coffee_shop"}:
        return "cafe"
    if amenity in ("school", "university", "college"):
        return "education"
    if amenity in ("hospital", "pharmacy", "clinic"):
        return "health"
    if amenity == "bank":
        return "finance"
    if amenity == "restaurant":
        return "food"
    if amenity == "marketplace":
        return "market"
    if tags.get("shop") in (
        "supermarket",
        "convenience",
        "mall",
        "tea",
        "coffee",
        "beverages",
    ):
        return "retail"
    if "office" in tags:
        return "office"
    if tags.get("highway") == "bus_stop":
        return "transit"
    if tags.get("railway") in ("station", "halt"):
        return "transit"
    return None


PoiTuple = tuple[str | None, str, float, float]  # tên, loại, kinh độ, vĩ độ


def parse_pois(data: dict[str, Any]) -> dict[str, PoiTuple]:
    out: dict[str, PoiTuple] = {}
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        cat = categorize(tags)
        if not cat:
            continue
        if el["type"] == "node":
            lat, lon = el.get("lat"), el.get("lon")
        else:
            c = el.get("center") or {}
            lat, lon = c.get("lat"), c.get("lon")
        if lat is None or lon is None:
            continue
        out[f"{el['type']}/{el['id']}"] = (tags.get("name:vi") or tags.get("name"), cat, lon, lat)
    return out
