"""Reuse unambiguous OSM evidence for a shared civic address, with no chain propagation."""

import re
from collections import defaultdict

import shapely as sh
from company_map import before_ward, observation
from lane_address import lane_key
from location_checks import OLD, metric
from toa_do import cleanq, flat
from urban_address import urban_key


def identity(address):
    match = OLD.search(address)
    if not match:
        return None
    key = lane_key(address) or urban_key(address)
    if not key:
        return None
    return flat(match[0].strip(", ")), *key


def simple(address):
    # A named tower, complex or block can denote another building at the same number.
    text = before_ward(address)
    text = re.sub(r"^(?:tầng \d+[a-z]?,\s*)+", "", text)
    return bool(re.match(r"^(?:(?:số(?: nhà)?|nhà(?: số)?)\s*)?\d", text))


def footprint_number(address, matcher, buildings, region):
    """Several OSM addresses can describe one footprint. Require literal civic tags."""
    key = urban_key(address)
    # "Kiệt" at the end of a personal name is not a lane prefix.
    if not key and (
        literal := re.fullmatch(
            r"(?:số(?: nhà)? )?([1-9]\d{0,3}[a-z]?),? (?:(?:phố|đường) )?(lý thường kiệt),?",
            before_ward(address),
        )
    ):
        key = literal[1], literal[2]
    if not key or not simple(address):
        return None
    points = [
        r for r in matcher.numbers.get(key, []) if sh.contains_xy(region, *r[-2:])
    ]
    outlines = [r for r in points if r[0] in buildings.by_id]
    if len(outlines) != 1 or len(points) < 2:
        return None
    oid, _, _, x, y = outlines[0]
    geom = buildings.by_id[oid]
    area = metric(geom)
    if not 12 <= area.area <= 25000 or not region.covers(geom):
        return None
    code = matcher.geo.ward(x, y)
    if not code or not matcher.geo.wards[code].covers(geom):
        return None
    for ref in points:
        if ref[0] != oid and not ref[0].startswith("node/"):
            return None
        pt = sh.Point(ref[-2:])
        if matcher.geo.ward(*ref[-2:]) != code or area.distance(metric(pt)) > 5:
            return None
    d, way = matcher.geo.nearest(key[1], (x, y))
    if not way or d > 100:
        return None
    # The footprint is the primary reference. Keep supporting nodes for audit only.
    return observation(
        "C",
        "local_building",
        " ".join(key),
        [r[0] for r in points],
        sh.Point(x, y),
        code,
        "so_nha_osm_cung_duong_bao",
        distance_m=round(d, 1),
        street_id=way,
    )


class Shared:
    def __init__(self, directory, base, extra):
        self.index = defaultdict(list)
        self.exact = defaultdict(list)
        for sid, row in directory.items():
            if row["trang_thai_vi_tri"] in (
                "thieu_dia_chi",
                "cung_ma_dia_chi_da_duyet",
            ):
                continue
            address = cleanq(row["dia_chi"])
            loc = extra.get(sid, base[sid])["location"] or {}
            verified = row["trang_thai_vi_tri"] == "da_duyet_dia_chi"
            if not verified and loc.get("tier") not in ("A", "B", "C", "I", "E"):
                continue
            rec = (sid, {} if verified else loc, address)
            self.exact[address.casefold()].append(rec)
            if key := identity(address):
                self.index[key].append(rec)

    def match(self, address, geo, region):
        address = cleanq(address)
        exact = self.exact.get(address.casefold(), [])
        key = identity(address)
        options = self.index.get(key, []) if key else exact
        if not options or len({v.get("wkt") for _, v, _ in options}) != 1:
            return None
        for sid, loc, original in sorted(exact or options):
            if not loc or loc.get("tier") not in ("A", "B", "C", "E"):
                continue
            xy = sh.from_wkt(loc["wkt"])
            if not region.contains(xy) or geo.ward(xy.x, xy.y) != loc["ward_code"]:
                continue
            if (
                exact
                and loc["tier"] == "E"
                and loc["method"]
                in ("alley_number", "alley_interpolation", "extended_interpolation")
            ):
                return {**loc, "reason": "trung_dia_chi_osm_uoc_tinh"}, sid
            if not key or not simple(address):
                continue
            _, _, road = key
            if loc["method"] not in {"house_number", "local_number"}:
                continue
            if (
                len(loc["osm_ids"]) != 1
                or "lech_ranh" in loc["reason"]
                or "xa_tuyen" in loc["reason"]
            ):
                continue
            distance, way = geo.nearest(road, xy.coords[0])
            if (
                not way
                or distance > 60
                or (loc.get("street_id") and loc["street_id"] != way)
            ):
                continue
            return {
                **loc,
                "tier": "C",
                "street_id": way,
                "distance_m": round(distance, 1),
                "method": "local_number",
                "reason": "cung_so_nha_duong_va_dia_ban_osm",
            }, sid
        return None
