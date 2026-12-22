"""Parse WeMap Search v2 GeoJSON responses into strict normalized place dicts."""

import math
import unicodedata
from collections.abc import Mapping
from typing import Any

VN_BBOX: tuple[float, float, float, float] = (102.0, 8.0, 110.0, 23.5)


def _normal(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(unicodedata.normalize("NFC", value).split())


def _join_parts(parts: list[str]) -> str:
    seen: set[str] = set()
    out: list[str] = []
    for raw in parts:
        cleaned = _normal(raw)
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(cleaned)
    return ", ".join(out)


def _first_text(mapping: Mapping[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = _normal(mapping.get(key))
        if value:
            return value
    return ""


def _house_road(mapping: Mapping[str, Any]) -> str:
    house = _first_text(mapping, ("house_number", "housenumber"))
    road = _first_text(mapping, ("road", "street"))
    return " ".join(p for p in (house, road) if p)


def _format_address_mapping(addr: Mapping[str, Any]) -> str:
    parts = [
        _house_road(addr),
        _first_text(addr, ("suburb", "quarter", "village", "neighbourhood", "hamlet")),
        _first_text(addr, ("city_district", "county", "district")),
        _first_text(addr, ("city", "state", "region")),
        _first_text(addr, ("country",)),
    ]
    return _join_parts(parts)


def _format_pelias_address(props: Mapping[str, Any]) -> str:
    parts = [
        _house_road(props),
        _first_text(props, ("neighbourhood", "locality", "suburb")),
        _first_text(props, ("county", "district", "city_district")),
        _first_text(props, ("city", "region", "state")),
        _first_text(props, ("country",)),
    ]
    return _join_parts(parts)


def _extract_coords(geom: Any) -> tuple[float, float] | None:
    if not isinstance(geom, Mapping) or geom.get("type") != "Point":
        return None
    coords = geom.get("coordinates")
    if not isinstance(coords, list | tuple) or len(coords) not in (2, 3):
        return None
    raw_lng, raw_lat = coords[0], coords[1]
    if (
        isinstance(raw_lng, bool)
        or isinstance(raw_lat, bool)
        or not isinstance(raw_lng, int | float)
        or not isinstance(raw_lat, int | float)
    ):
        return None
    lng = float(raw_lng)
    lat = float(raw_lat)
    if not (math.isfinite(lng) and math.isfinite(lat)):
        return None
    min_lng, min_lat, max_lng, max_lat = VN_BBOX
    if not (min_lng <= lng <= max_lng and min_lat <= lat <= max_lat):
        return None
    return (lng, lat)


def parse_places(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Convert WeMap Search v2 GeoJSON FeatureCollection to normalized Vietnam place dicts."""
    if (
        not isinstance(payload, Mapping)
        or payload.get("type") != "FeatureCollection"
        or not isinstance(payload.get("features"), list)
    ):
        raise ValueError("Invalid WeMap GeoJSON payload")

    places: list[dict[str, Any]] = []
    seen: set[tuple[float, float, str, str]] = set()

    for feature in payload["features"]:
        if not isinstance(feature, Mapping):
            continue
        ftype = feature.get("type")
        if ftype is not None and ftype != "Feature":
            continue
        coords = _extract_coords(feature.get("geometry"))
        if coords is None:
            continue
        props = feature.get("properties")
        if not isinstance(props, Mapping):
            continue

        raw_addr = props.get("address")
        addr_map = raw_addr if isinstance(raw_addr, Mapping) else None
        address = (
            _normal(props.get("display_name"))
            or _normal(props.get("label"))
            or (_normal(raw_addr) if isinstance(raw_addr, str) else "")
            or (_format_address_mapping(addr_map) if addr_map is not None else "")
            or _format_pelias_address(props)
        )
        name = (
            _normal(props.get("name"))
            or (_house_road(addr_map) if addr_map is not None else "")
            or _house_road(props)
            or (address.split(",", 1)[0].strip() if address else "")
        )
        if not name and not address:
            continue

        lng, lat = coords
        dedupe_key = (round(lng, 6), round(lat, 6), name.casefold(), address.casefold())
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        places.append({"name": name, "address": address, "lng": lng, "lat": lat, "source": "wemap"})

    return places


def search_json(payload: Any) -> list[dict[str, Any]]:
    """The existing offline batch tool requests a jsonv2 list. SDK plugins may return GeoJSON."""
    if isinstance(payload, list):
        features = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            try:
                x, y = item["lon"], item["lat"]
                if isinstance(x, bool) or isinstance(y, bool):
                    continue
                features.append(
                    {
                        "type": "Feature",
                        "properties": item,
                        "geometry": {"type": "Point", "coordinates": [float(x), float(y)]},
                    }
                )
            except (KeyError, ValueError, TypeError, OverflowError):
                continue
        payload = {"type": "FeatureCollection", "features": features}
    return parse_places(payload)[:5]
