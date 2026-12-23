"""Navigation references stay independent from the directory's geocoded points."""

import shapely as sh
from company_map import CREDIT
from location_checks import metric
from short_lane import representative


def entrance(network, route, region, code):
    found = network.entrance(route["label"], route["wkt"])
    if not found:
        return None
    xy, parent, _ = found
    if network.geo.ward(*xy) != code or not sh.contains_xy(region, *xy):
        return None
    ways = [
        f"way/{way}"
        for way, geom in network.geo.roads[route["label"]]
        if f"way/{way}" in route["osm_ids"] and geom.distance(sh.Point(xy)) < 1e-7
    ]
    if not ways or f"way/{parent}" in ways:
        return None
    return xy, f"way/{parent}"


def guide(item, route, tier, xy, recovered, ids, method, *, buildings=0, span=None):
    geometry = sh.from_wkt(route["wkt"])
    return {
        **{k: item[k] for k in ("site_id", "ten", "dia_chi", "ma_so")},
        "tier": tier,
        "method": method,
        "label": route["label"],
        "ward_code": route["ward_code"],
        "lon": xy[0],
        "lat": xy[1],
        "route": route["wkt"],
        "way_ids": sorted(set(route["osm_ids"])),
        "osm_ids": sorted(set(ids)),
        "length_m": round(metric(geometry).length, 2),
        "footprints": buildings,
        "recovered": recovered,
        "verified": False,
        "is_address": False,
        "span_m": span,
        "attribution": CREDIT,
    }


def guides(network, item, route, region, recovered, count):
    code = route.get("ward_code")
    if not code:
        return
    hit = entrance(network, route, region, code)
    if not hit:
        return
    xy, way = hit
    yield guide(
        item, route, "G", xy, recovered, [way], "lane_entrance", buildings=count
    )
    if not recovered and (center := representative(network, route, region, code, xy)):
        yield guide(
            item,
            route,
            "F",
            center,
            False,
            route["osm_ids"],
            "lane_representative",
            buildings=count,
        )
