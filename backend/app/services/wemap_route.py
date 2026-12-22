"""Adapt the WeMap v2 route wire format used by wemap-gl-js 0.0.4."""

import math
from typing import Any

from app.services.isochrones import Mode
from app.services.wemap import Gateway

Point = tuple[float, float]


def decode(encoded: str) -> list[list[float]]:
    """Polyline5 stores latitude first. Return GeoJSON longitude first."""
    if not isinstance(encoded, str) or len(encoded) > 300000:
        raise ValueError("Invalid path")
    values = [0, 0]
    coords = []
    pos = 0
    while pos < len(encoded):
        for axis in (0, 1):
            value = 0
            for shift in range(0, 30, 5):
                if pos >= len(encoded) or not 63 <= ord(encoded[pos]) <= 126:
                    raise ValueError("Invalid polyline")
                part = ord(encoded[pos]) - 63
                pos += 1
                value |= (part & 31) << shift
                if part < 32:
                    break
            else:
                raise ValueError("Invalid delta")
            values[axis] += (value >> 1) ^ -(value & 1)
        y, x = values
        if not (10200000 <= x <= 11000000 and 800000 <= y <= 2350000):
            raise ValueError("Outside coverage")
        coords.append([x / 1e5, y / 1e5])
    if len(coords) < 2 or all(p == coords[0] for p in coords):
        raise ValueError("Empty route")
    return coords


def directions(
    provider: Gateway, origin: Point, destination: Point, mode: Mode
) -> tuple[dict[str, Any] | None, str | None]:
    params = {
        "profile": "foot" if mode == "walk" else "motorcycle",
        "locale": "vi",
        "elevation": "false",
        "instructions": "true",
        "point": [f"{lat},{lng}" for lng, lat in (origin, destination)],
    }

    def parse(raw: Any) -> dict[str, Any]:
        path = raw["paths"][0]
        length, ms = path["distance"], path["time"]
        if not all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in (length, ms)):
            raise ValueError("Invalid route metrics")
        line = decode(path["points"])
        if math.dist(line[0], origin) > 0.003 or math.dist(line[-1], destination) > 0.003:
            raise ValueError("Wrong endpoints")
        return {
            "mode": mode,
            "source": "wemap",
            "attribution": "© WeMap",
            "origin": origin,
            "destination": destination,
            "distance_m": length,
            "duration_s": ms / 1000,
            "geometry": {"type": "LineString", "coordinates": line},
            "note": "Thời gian theo lộ trình WeMap, cần đối chiếu điều kiện đi lại.",
        }

    return provider.execute("route", params, parse)
