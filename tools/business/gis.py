"""Kiểm tra nhanh điểm trong vùng GeoJSON WGS84, không cần thư viện ngoài."""

import json
from pathlib import Path


def check_ring(x, y, ring):
    inside = False
    for (xa, ya), (xb, yb) in zip(ring, ring[1:], strict=False):
        if not min(ya, yb) - 1e-10 <= y <= max(ya, yb) + 1e-10:
            continue
        if (
            abs((y - ya) * (xb - xa) - (x - xa) * (yb - ya)) <= 1e-10 * (abs(xb - xa) + abs(yb - ya))
            and min(xa, xb) - 1e-10 <= x <= max(xa, xb) + 1e-10
        ):
            return -1
        if (ya > y) != (yb > y) and x < (xb - xa) * (y - ya) / (yb - ya) + xa:
            inside = not inside
    return int(inside)


def boxes(path=None):
    path = (
        Path(path)
        if path
        else Path(__file__).resolve().parents[2] / "data" / "raw" / "hn_126_danso_2025.geojson"
    )
    out = []
    for obj in json.loads(path.read_text(encoding="utf-8"))["features"]:
        geo = obj["geometry"]
        for poly in geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]:
            xs, ys = zip(*poly[0], strict=True)
            out.append((min(xs), min(ys), max(xs), max(ys), poly, obj["properties"]["ma_xa"]))
    return out


def locate(x, y, areas):
    found = set()
    for xmin, ymin, xmax, ymax, poly, code in areas:
        if xmin <= x <= xmax and ymin <= y <= ymax:
            status = check_ring(x, y, poly[0])
            if status == -1:
                return "TREN_BIEN"
            if status == 0:
                continue
            holes = [check_ring(x, y, h) for h in poly[1:]]
            if -1 in holes:
                return "TREN_BIEN"
            if 1 not in holes:
                found.add(code)
    if len(found) > 1:
        return "CHONG_LAN"
    return next(iter(found), "NGOAI_HOAC_HO_RANH")
