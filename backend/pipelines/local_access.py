"""Approximate frontage references on a named street. Never claim the address of a nearby shop."""

import re

import shapely as sh
from shapely.ops import nearest_points

from pipelines.address_variants import named_route
from pipelines.house_brackets import along_road
from pipelines.location_buildings import LICENSE, OSM
from pipelines.location_keys import Address
from pipelines.location_match import Pin, meters
from pipelines.spatial_evidence import tight


def cluster(site, route, evidence):
    pins = evidence.local(site, evidence.routes.get(route, []))
    if len({p.xy for p in pins}) < 2:
        return None
    picked = tight(pins, 250)
    if picked:
        return "lane_cluster" if route[0] else "street_cluster", picked, pins
    return None


def anchor(site, key, evidence):
    if not key.house.isdigit() or not 1 <= int(key.house) <= 1999:
        return None
    hits = []
    for delta in range(2, 13, 2):
        for sign in (1, -1):
            h = int(key.house) + delta * sign
            if h <= 0:
                continue
            pins = evidence.local(site, evidence.numbers.get(key._replace(house=str(h)), []))
            if pins:
                ref = tight(pins, 35)
                if not ref:
                    return None
                hits.append((delta, ref))
    if len(hits) < 2:
        if hits and hits[0][0] <= 6:
            return "adjacent", hits[0][1], [hits[0][1]]
        return None
    pins = [p for _, p in hits]
    if len({p.xy for p in pins}) < 2 or not tight(pins, 150):
        return None
    return "sequence", hits[0][1], pins


def segment(site, route, roads):
    poly = roads.geo.bound(site.district)
    if poly is None:
        return None
    parts = [(i, line.intersection(poly)) for i, line in roads.lines.get(route, []) if line.intersects(poly)]
    if not parts:
        return None
    geom = sh.union_all([g for _, g in parts])
    if geom.geom_type not in ("LineString", "MultiLineString") or geom.length < 0.00012:
        return None
    if geom.buffer(0.00018).geom_type != "Polygon":
        return None
    # Project onto this actual OSM road, not an administrative centre.
    mid = nearest_points(geom, geom.centroid)[0]
    xy = mid.x, mid.y
    if any(meters(xy, (x, y)) > 700 for x, y in sh.get_coordinates(geom)):
        return None
    ward = roads.geo.ward(xy)
    if not ward or not roads.geo.tree.geometries[roads.geo.codes.index(ward)].covers(geom):
        return None
    label = ("Ngõ " + route[0] + " " if route[0] else "") + route[1]
    p = Pin(
        ", ".join(sorted(i for i, _ in parts)), "osm_road", "Đường OSM", label, ward, xy, 0.2, OSM, LICENSE
    )
    if roads.geo.accepts(site, p):
        return "local_road", p, [p]
    return None


def access(site, roads, evidence, key):
    route = named_route(site.address)
    if not route:
        return None
    alley, street = route
    if len(street) < 4:
        return None
    if key and not key.sub:
        ref = along_road(site, key, roads, evidence) or anchor(site, key, evidence)
        if ref:
            return ref
    ref = cluster(site, route, evidence) or segment(site, route, roads)
    if ref:
        return ref
    if alley and re.fullmatch("[1-9][0-9]{0,2}", alley):
        # The parent street's numbered frontage is a hint, not a confirmed alley entrance.
        parent = Address(alley, "", "", street)
        hits = evidence.local(site, evidence.numbers.get(parent, []))
        ref = tight(hits, 35)
        if ref:
            return "frontage", ref, hits
        ref = anchor(site, parent, evidence)
        if ref:
            return "frontage", ref[1], ref[2]
        # Only a parent-street hint when the exact lane is missing from the map.
        if not roads.lines.get(route):
            main = roads.lookup(site.district, "", street)
            if main and roads.geo.accepts(site, main):
                return "parent", main, [main]
            part = segment(site, ("", street), roads)
            if part:
                return "parent", part[1], part[2]
    return None
