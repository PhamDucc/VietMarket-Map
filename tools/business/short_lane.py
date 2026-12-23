"""A route midpoint is an opt-in visual reference only, never a company observation."""

import shapely as sh
from location_checks import metric


def representative(network, route, region, ward, entrance):
    if not entrance or not ward:
        return None
    line = sh.from_wkt(route["wkt"])
    if line.geom_type != "LineString" or not line.is_simple or line.is_closed:
        return None
    if not region.covers(line) or not network.geo.wards[ward].covers(line):
        return None
    # Do not use a short piece produced by a ward boundary clipping a longer road.
    ways = [
        geom for _, geom in network.geo.roads[route["label"]] if geom.intersects(region)
    ]
    if not ways or any(not region.covers(g) for g in ways):
        return None
    if line.distance(sh.Point(entrance)) > 1e-7:
        return None
    path = metric(line)
    if not 5 <= path.length <= 100:
        return None
    point = path.interpolate(0.5, normalized=True)
    xy = round(point.x / 103960, 7), round(point.y / 110720, 7)
    if network.geo.ward(*xy) != ward or not sh.contains_xy(region, *xy):
        return None
    return xy
