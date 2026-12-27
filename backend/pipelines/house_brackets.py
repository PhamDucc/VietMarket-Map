"""Estimate between two same-parity numbered neighbours only on a simple mapped road."""

import shapely as sh
from shapely.affinity import scale

from pipelines.location_buildings import LICENSE, OSM
from pipelines.location_match import Pin, meters
from pipelines.spatial_evidence import tight


def along_road(site, key, roads, evidence, *, split=False):
    if key.sub or not key.house.isdigit() or int(key.house) > 1999:
        return None
    ways = roads.lines.get((key.alley, key.street))
    if not ways:
        return None
    anchors = []
    number = int(key.house)
    for sign in (-1, 1):
        for step in range(2, 13, 2):
            n = number + sign * step
            if n <= 0:
                break
            points = evidence.local(site, evidence.numbers.get(key._replace(house=str(n)), []))
            if not points:
                continue
            ref = tight(points, 15)
            if not ref:
                return None
            anchors.append((n, ref))
            break
    if len(anchors) != 2:
        return None
    (a, p), (b, q) = anchors
    if p.ward != q.ward or b - a > 14 or not 5 <= meters(p.xy, q.xy) <= 110:
        return None
    near = [(i, g) for i, g in ways if g.distance(sh.Point(p.xy)) < 0.0015]
    if not near:
        return None
    merged = sh.line_merge(sh.union_all([g for _, g in near]))
    if split and merged.geom_type == "MultiLineString":
        # Both observations must support exactly one continuous carriageway.
        plausible = [
            line
            for line in merged.geoms
            if all(
                scale(line, xfact=103960, yfact=110720, origin=xy).distance(sh.Point(xy)) <= 30
                for xy in (p.xy, q.xy)
            )
        ]
        if len(plausible) != 1:
            return None
        merged = plausible[0]
    if merged.geom_type != "LineString" or not merged.is_simple or merged.is_ring:
        return None
    path = scale(merged, xfact=103960, yfact=110720, origin=(0, 0))
    pts = [sh.Point(x * 103960, y * 110720) for x, y in (p.xy, q.xy)]
    if max(path.distance(v) for v in pts) > 30:
        return None
    start, end = [path.project(v) for v in pts]
    if not 4 <= abs(end - start) <= 130:
        return None
    point = path.interpolate(start + (end - start) * (number - a) / (b - a))
    xy = (point.x / 103960, point.y / 110720)
    pin = Pin(
        p.rid + " / " + q.rid,
        "linear",
        "Nội suy trên đường OSM",
        site.address,
        p.ward,
        xy,
        0.45,
        " · ".join(dict.fromkeys([OSM, p.source, q.source])),
        " · ".join(dict.fromkeys([LICENSE, p.license, q.license])),
    )
    return ("linear", pin, [p, q]) if evidence.geo.accepts(site, pin) else None
