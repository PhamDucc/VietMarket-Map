"""Constrained alley references. Never interpret a route midpoint as a house."""

import gzip
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import shapely as sh

from pipelines.location_buildings import LICENSE, OSM
from pipelines.location_keys import Address, core, parse
from pipelines.location_match import Geography, Pin, Site, meters
from pipelines.location_sources import Index


def slash(address: str) -> list[Address]:
    m = re.fullmatch(r"(\d{1,4})/(\d{1,4})(?:/(\d{1,4}))? (.+)", core(address))
    if not m:
        return []
    a, b, c, street = m.groups()
    paths = [f"{a} ngach {b} ngo {c}", f"{c} ngach {b} ngo {a}"] if c else [f"{a} ngo {b}", f"{b} ngo {a}"]
    return sorted({k for v in paths if (k := parse(v + " " + street))})


def osm_addresses(raw: Path, geo: Geography) -> list[Pin]:
    result = []
    with gzip.open(raw / "hanoi_addresses.jsonl.gz", "rt", encoding="utf8") as stream:
        for rid, h, street, x, y in map(json.loads, stream):
            if not h or not street:
                continue
            address = f"{h} {street}"
            key = parse(address)
            if key and key.alley and (ward := geo.ward((x, y))):
                result.append(Pin(rid, "osm_alley", "", address, ward, (x, y), 0.82, OSM, LICENSE))
    return result


def routes(raw: Path) -> dict[tuple[str, str], list[tuple[str, Any]]]:
    result: dict[tuple[str, str], list[tuple[str, Any]]] = defaultdict(list)
    with gzip.open(raw / "hanoi_roads.jsonl.gz", "rt", encoding="utf8") as stream:
        for rid, label, *rest in map(json.loads, stream):
            if not label or not label.lower().startswith("ngõ "):
                continue
            k = parse("1 " + label)
            if k and k.alley and not k.sub:
                result[k.alley, k.street].append((f"way/{rid}", sh.from_wkt(rest[-1])))
    return result


def interpolate(k: Address, idx: Index, site: Site, geo: Geography, line: Any) -> Pin | None:
    if not k.house.isdigit() or k.sub:
        return None
    anchors = []
    for sign in (-1, 1):
        for step in range(2, 11, 2):
            n = int(k.house) + sign * step
            if n < 1:
                break
            valid = [p for p in idx.get(k._replace(house=str(n)), []) if geo.accepts(site, p)]
            if not valid:
                continue
            if len(valid) != 1 or line.distance(sh.Point(*valid[0].xy)) * 110720 > 20:
                return None
            anchors.append((n, valid[0]))
            break
    if len(anchors) != 2:
        return None
    (a, left), (b, right) = anchors
    if left.ward != right.ward or b - a > 10 or not 4 <= meters(left.xy, right.xy) <= 60:
        return None
    start = line.project(sh.Point(*left.xy))
    end = line.project(sh.Point(*right.xy))
    if not 3 <= abs(start - end) * 110720 <= 65:
        return None
    p = line.interpolate(start + (end - start) * (int(k.house) - a) / (b - a))
    if geo.ward((p.x, p.y)) != left.ward:
        return None
    return Pin(
        left.rid + " / " + right.rid,
        "interpolation",
        "Nội suy cùng bên ngõ",
        site.address,
        left.ward,
        (p.x, p.y),
        0.6,
        " · ".join(dict.fromkeys([OSM, left.source, right.source])),
        " · ".join(dict.fromkeys([LICENSE, left.license, right.license])),
    )


def lane_ref(
    site: Site, geo: Geography, roads: dict[tuple[str, str], list[tuple[str, Any]]], idx: Index
) -> Pin | None:
    k = site.key
    if not k or not k.alley or k.sub:
        return None
    segments = roads.get((k.alley, k.street))
    if not segments:
        return None
    line = sh.line_merge(sh.union_all([g for _, g in segments]))
    if line.geom_type != "LineString" or line.is_ring or not line.is_simple:
        return None
    estimate = interpolate(k, idx, site, geo, line)
    if estimate and geo.accepts(site, estimate):
        return estimate
    if not 5 <= line.length * 110720 <= 120:
        return None
    centre = line.interpolate(0.5, normalized=True)
    xy = (centre.x, centre.y)
    ward = geo.ward(xy)
    if not ward or not geo.tree.geometries[geo.codes.index(ward)].contains(line):
        return None
    w, d = site.district
    if d and (len(geo.former.get(w, [])) != 1 or not geo.former[w][0].contains(line)):
        return None
    marker = Pin(
        ", ".join(r for r, _ in segments),
        "lane",
        "Mốc ngõ ngắn",
        f"Ngõ {k.alley} {k.street}",
        ward,
        xy,
        0.5,
        OSM,
        LICENSE,
    )
    return marker if geo.accepts(site, marker) else None
