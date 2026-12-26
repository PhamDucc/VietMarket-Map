"""Low confidence references on a single named road inside the supplied ward."""

import gzip
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

import shapely as sh
from shapely.affinity import scale
from shapely.ops import nearest_points

from app.services.address_parts import clean, fold
from pipelines.location_buildings import LICENSE, OSM
from pipelines.location_match import Geography, Pin, Site, meters
from pipelines.location_sources import Index


def road_key(name: str) -> str:
    return re.sub(r"^(?:duong|pho) ", "", fold(name))


def segment(lines: list[Any], polygon: Any) -> tuple[float, float] | None:
    clipped = [line.intersection(polygon) for line in lines if polygon.intersects(line)]
    if not clipped:
        return None
    joined = sh.union_all(clipped)
    if joined.geom_type not in ("LineString", "MultiLineString"):
        return None
    line = sh.line_merge(joined)
    if not line.is_simple or line.is_ring:
        return None
    metric = scale(line, xfact=103960, yfact=110720, origin=(0, 0))
    if metric.length < 12:
        return None
    if metric.geom_type == "LineString":
        mid = metric.interpolate(0.5, normalized=True)
    else:
        if metric.buffer(10).geom_type != "Polygon":
            return None
        mid = nearest_points(metric, metric.centroid)[0]
    if any(sh.Point(x, y).distance(mid) > 400 for x, y in sh.get_coordinates(metric)):
        return None
    xy = (mid.x / 103960, mid.y / 110720)
    return xy if polygon.contains(sh.Point(*xy)) else None


class Corridors:
    def __init__(self, raw: Path, geo: Geography, alleys: dict[tuple[str, str], list[tuple[str, Any]]]):
        self.geo = geo
        self.lines: dict[tuple[str, str], list[tuple[str, Any]]] = defaultdict(list, alleys)
        with gzip.open(raw / "hanoi_roads.jsonl.gz", "rt", encoding="utf8") as f:
            for rid, label, *rest in map(json.loads, f):
                if label and not fold(label).startswith(("ngo ", "ngach ", "hem ")):
                    self.lines["", road_key(label)].append((f"way/{rid}", sh.from_wkt(rest[-1])))
        self.lookup = lru_cache(maxsize=12000)(self._lookup)
        self.places: dict[str, dict[str, Pin]] = defaultdict(dict)
        with gzip.open(raw / "hanoi_landmarks.jsonl.gz", "rt", encoding="utf8") as stream:
            for rid, kind, category, names, _, _, x, y in map(json.loads, stream):
                if kind != "place" or category not in {"hamlet", "village"} or not names:
                    continue
                ward = geo.ward((x, y))
                if not ward:
                    continue
                for name in names:
                    label = locality_name(name)
                    if label:
                        self.places[label][rid] = Pin(
                            rid, "village", name, "Mốc thôn/làng OSM", ward, (x, y), 0.2, OSM, LICENSE
                        )

    def village(self, site: Site) -> Pin | None:
        if site.key or not site.district[0].startswith("xa "):
            return None
        labels = {
            locality_name(s)
            for s in re.split("[,;]", site.address)
            if clean(s).startswith(("thôn ", "làng "))
        }
        if len(labels) != 1:
            return None
        entries = self.places.get(next(iter(labels)), {})
        valid = [p for p in entries.values() if self.geo.accepts(site, p)]
        return valid[0] if len(valid) == 1 else None

    def _lookup(self, district: tuple[str, str], alley: str, street: str) -> Pin | None:
        w, d = district
        geo = self.geo
        candidates = self.lines.get((alley, street))
        if not candidates or not w:
            return None
        if d:
            polys = geo.former.get(w, [])
            if len(polys) != 1 or geo.districts.get(w) != {d}:
                return None
            poly = polys[0]
        else:
            codes = geo.current.get(w, [])
            if len(codes) != 1:
                return None
            poly = geo.tree.geometries[geo.codes.index(codes[0])]
        edges = [(i, g) for i, g in candidates if g.intersects(poly)]
        xy = segment([g for _, g in edges], poly)
        if not xy or not (ward := geo.ward(xy)):
            return None
        current = geo.tree.geometries[geo.codes.index(ward)]
        if d and any(not current.covers(g.intersection(poly)) for _, g in edges):
            return None
        return Pin(
            ", ".join(sorted({i for i, _ in edges})),
            "corridor",
            "Đoạn đường tham khảo",
            (f"Ngõ {alley} " if alley else "") + street,
            ward,
            xy,
            0.3,
            OSM,
            LICENSE,
        )

    def match(self, site: Site) -> Pin | None:
        k = site.key
        if not k or len(k.street) < 4 or not re.fullmatch("[a-z0-9 ]+", k.street):
            return None
        pin = self.lookup(site.district, k.alley, k.street)
        return pin if pin and self.geo.accepts(site, pin) else None


def locality_name(value: str) -> str:
    label = re.sub(r"^(thôn|làng) ", "", clean(value))
    return label if 2 <= len(label.split()) <= 5 and all(w.isalpha() for w in label.split()) else ""


def bracket(site: Site, geo: Geography, index: Index, roads: Corridors | None = None) -> Pin | None:
    """Only estimate between two distinct same-parity nearby addresses."""
    key = site.key
    if not key or not key.house.isdigit() or key.sub:
        return None
    number = int(key.house)
    anchors = []
    for direction in (-1, 1):
        for step in range(2, 11, 2):
            n = number + direction * step
            valid = [p for p in index.get(key._replace(house=str(n)), []) if geo.accepts(site, p)]
            if not valid:
                continue
            if any(p.ward != valid[0].ward or meters(p.xy, valid[0].xy) > 12 for p in valid):
                return None
            anchors.append((n, max(valid, key=lambda p: (p.score, p.rid))))
            break
    if len(anchors) != 2:
        return None
    (a, left), (b, right) = anchors
    if (
        b - a > 12
        or left.ward != right.ward
        or left.rid == right.rid
        or not 5 <= meters(left.xy, right.xy) <= 90
    ):
        return None
    ratio = (number - a) / (b - a)
    x, y = left.xy
    xy = x + ratio * (right.xy[0] - x), y + ratio * (right.xy[1] - y)
    if roads is not None and not all(p.layer in {"osm_house", "osm_alley"} for p in (left, right)):
        # A POI address alone is weak. Require independent OSM street geometry at both ends.
        ways = roads.lines.get((key.alley, key.street), [])
        for point in (left.xy, right.xy, xy):
            if not any(line.distance(sh.Point(*point)) <= 0.00035 for _, line in ways):
                return None
    pin = Pin(
        left.rid + " / " + right.rid,
        "bracket",
        "Ước tính giữa hai số cùng bên",
        site.address,
        left.ward,
        xy,
        0.45,
        " · ".join(dict.fromkeys([left.source, right.source])),
        " · ".join(dict.fromkeys([left.license, right.license])),
    )
    return pin if geo.accepts(site, pin) else None
