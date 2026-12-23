"""Offline alley evidence. Entrances are navigation aids, never company locations."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

import shapely as sh
from company_map import CREDIT, before_ward, number_keys, observation, unsafe_address
from local_brackets import consistent
from location_checks import Geography, historic_name, metric
from place_index import one_site, rows
from shapely.ops import substring
from vn_address import street_key

LANE_START = re.compile(r"^(ngõ|ngách|hẻm|kiệt)\s+")
NUMBER = re.compile(r"[1-9]\d{0,3}[a-z]?")
SUBLEVEL = re.compile(r"\b(?:ngách|hẻm|kiệt)\s*\d", re.IGNORECASE)


def canonical(street):
    """Retain every sub-lane component, including the parent alley number."""
    text = street_key(street)
    text = re.sub(r"^nghách (?=\d)", "ngách ", text)
    text = re.sub(r"^(ngõ|ngách|hẻm) số (?=\d)", r"\1 ", text)
    text = re.sub(r"^ngách (\d+[a-z]?) ngõ (\d+[a-z]?) (.+)$", r"ngách \2/\1 \3", text)
    text = re.sub(
        r"^hẻm (\d+[a-z]?) ngách (\d+[a-z]?)/(\d+[a-z]?) ", r"hẻm \2/\3/\1 ", text
    )
    text = re.sub(r"^ngõ (\d+[a-z]?/\d+[a-z]?/\d+[a-z]? )", r"hẻm \1", text)
    return re.sub(r"^ngõ (\d+[a-z]?/\d+[a-z]? )", r"ngách \1", text)


def parent_of(name):
    if match := re.fullmatch(r"hẻm (\d+[a-z]?/\d+[a-z]?)/\d+[a-z]? (.+)", name):
        return f"ngách {match[1]} {match[2]}"
    if match := re.fullmatch(r"ngõ \d+[a-z]? (.+)", name):
        return match[1]
    if match := re.fullmatch(r"ngách (\d+[a-z]?)/\d+[a-z]? (.+)", name):
        return f"ngõ {match[1]} {match[2]}"
    return None


def parse_number(address, lane):
    """Only use explicit house numbers for the most specific lane in the address."""
    address = re.sub(r"\bnghách(?=\s*\d)", "ngách", address, flags=re.IGNORECASE)
    address = re.sub(r"^nhà\s+(?=\d)", "Số ", address, flags=re.IGNORECASE)
    text = before_ward(address)
    if unsafe_address(text) or re.search(r"\b(thôn|xóm|tổ|lô|cụm|khu|km)\b", text):
        return None
    if not LANE_START.match(lane) or (
        SUBLEVEL.search(text) and lane.startswith("ngõ ")
    ):
        return None
    pairs = {(n, canonical(s)) for n, s in number_keys(address)}
    if len(pairs) != 1:
        return None
    n, s = pairs.pop()
    if s == lane and NUMBER.fullmatch(n):
        return n
    return None


class Alleys:
    def __init__(self, geo, raw: Path):
        self.geo = geo
        self.children = defaultdict(lambda: defaultdict(list))
        for name, ways in geo.roads.items():
            child = canonical(name)
            if m := re.fullmatch(r"ngách (\d+[a-z]?)/([1-9]\d{0,3}) (.+)", child):
                self.children["ngõ " + m[1] + " " + m[3]][int(m[2])].extend(ways)
        self.houses = defaultdict(lambda: defaultdict(list))
        for oid, no, road, x, y in rows(raw / "hanoi_addresses.jsonl.gz"):
            key = canonical(road)
            no = re.sub(r"^(?:số(?: nhà)?|nhà số)\s*", "", no.strip().lower())
            no = no.lstrip("0")
            if LANE_START.match(key) and NUMBER.fullmatch(no):
                self.houses[key][no].append((oid, x, y))

    def entrance(self, label, wkt):
        """Find a real intersection with the parent, never the first vertex of a clip."""
        lane = canonical(label)
        parent = parent_of(lane)
        if not parent or parent not in self.geo.roads:
            return None
        line = sh.from_wkt(wkt)
        if (
            line.geom_type not in ("LineString", "MultiLineString")
            or not line.is_simple
        ):
            return None
        crossings = {}
        for way, road in self.geo.roads[parent]:
            if not line.intersects(road):
                continue
            for hit in sh.get_parts(line.intersection(road)):
                if hit.geom_type != "Point":
                    return None
                crossings[(round(hit.x, 7), round(hit.y, 7))] = way
        if len(crossings) != 1:
            return None
        xy, parent_way = next(iter(crossings.items()))
        # Stop at the first fork. Disconnected fragments might be another alley.
        parts = list(sh.get_parts(line))
        starts = [p for p in parts if p.distance(sh.Point(xy)) < 1e-7]
        if len(starts) != 1 or starts[0].is_closed:
            return None
        connected = starts[0]
        pending = [p for p in parts if p != connected]
        while pending:
            adjacent = [p for p in pending if connected.intersects(p)]
            if not adjacent:
                return None
            connected = sh.union_all([connected, *adjacent])
            pending = [p for p in pending if p not in adjacent]
        path = metric(starts[0])
        along = path.project(metric(sh.Point(xy)))
        if min(along, path.length - along) > 1.0 or path.length < 5:
            return None
        if along > path.length / 2:
            path = sh.reverse(path)
        if not self.geo.ward(*xy):
            return None
        return xy, parent_way, path

    def branch_anchors(self, label, wkt):
        """Only actual junctions of a unique, numbered child with the selected lane."""
        lane = sh.from_wkt(wkt)
        points = {}
        for n, segments in self.children.get(label, {}).items():
            crossings = {}
            for way, g in segments:
                if not lane.intersects(g):
                    continue
                for p in sh.get_parts(lane.intersection(g)):
                    if p.geom_type == "Point" and p.distance(g.boundary) < 1e-7:
                        crossings[round(p.x, 7), round(p.y, 7)] = way
            if len(crossings) == 1:
                xy, way = next(iter(crossings.items()))
                points[n] = (f"way/{way}", *xy)
        return points

    def estimate(self, row, *, ignore=None, bounded=False, local=False):
        address = row["dia_chi"]
        old = row["location"]
        if not old or old.get("method") != "alley" or old["tier"] != "R":
            return None
        name = canonical(old["label"])
        number = parse_number(address, name)
        if not number or not historic_name(address):
            return None
        regions = self.geo.regions(address)
        if len(regions) != 1:
            return None
        rid, region = regions[0]
        line = sh.from_wkt(old["wkt"])
        mouth = self.entrance(old["label"], old["wkt"])
        trunk = line
        if line.geom_type == "MultiLineString":
            if not mouth:
                return None
            trunk = next(g for g in line.geoms if g.distance(sh.Point(mouth[0])) < 1e-7)
        path = mouth[2] if mouth else metric(trunk)
        houses = self.houses.get(name, {})

        def on_lane(no):
            if no == ignore:
                return None
            records = houses.get(no, [])
            if not records or not all(sh.contains_xy(region, *r[-2:]) for r in records):
                return None
            wards = {self.geo.ward(*r[-2:]) for r in records}
            if len(wards) != 1 or None in wards:
                return None
            for record in records:
                point = metric(sh.Point(record[-2:]))
                if point.distance(path) > 25:
                    return None
                if line.geom_type == "MultiLineString" and any(
                    point.distance(metric(g)) <= point.distance(path) + 1
                    for g in line.geoms
                    if g != trunk
                ):
                    return None
            return one_site(records)

        def result(kind, xy, ids, reason, span=None):
            code = self.geo.ward(*xy)
            d, way = self.geo.nearest(old["label"], xy)
            if old.get("ward_code") and code != old["ward_code"]:
                return None
            if not code or not sh.contains_xy(region, *xy) or d is None or d > 25:
                return None
            if f"way/{way}" not in old["osm_ids"] or len(ids) != len(set(ids)):
                return None
            return observation(
                "E",
                kind,
                f"{number} {name}",
                ids,
                sh.Point(xy),
                code,
                reason,
                street_id=way,
                historic_id=rid,
                distance_m=round(d, 1),
                span_m=round(span, 1) if span is not None else None,
            )

        if number in houses and number != ignore:
            a = on_lane(number)
            return (
                result("alley_number", a[-2:], [a[0]], "khop_so_nha_ngo") if a else None
            )
        if (
            not number.isdigit()
            or trunk.geom_type != "LineString"
            or trunk.is_closed
            or not trunk.is_simple
        ):
            return None
        n = int(number)
        if bounded and any(re.fullmatch(number + "[a-z]", tag) for tag in houses):
            return None
        if n > 500:
            return None
        # Only anchors along the selected trunk may determine an offset.
        observations = {}
        for label in houses:
            if not label.isdigit() or abs(int(label) - n) > 40:
                continue
            a = on_lane(label)
            if a:
                observations[int(label)] = (a, path.project(metric(sh.Point(a[-2:]))))
        branches = set()
        for v, a in self.branch_anchors(name, trunk.wkt).items():
            if str(v) in houses or v == n or abs(v - n) > 40:
                continue
            if sh.contains_xy(region, *a[-2:]) and self.geo.ward(*a[-2:]):
                observations[v] = (a, path.project(metric(sh.Point(a[-2:]))))
                branches.add(v)
        # Prefer same-parity witnesses. A tighter bound applies across opposite sides.
        for same in [True, False]:
            lo = max(
                (v for v in observations if v < n and (not same or (n - v) % 2 == 0)),
                default=None,
            )
            hi = min(
                (v for v in observations if v > n and (not same or (v - n) % 2 == 0)),
                default=None,
            )
            if (
                not lo
                or not hi
                or hi - lo
                > (
                    40
                    if same
                    else (24 if local or (bounded and path.length <= 120) else 14)
                )
            ):
                continue
            if bounded and any(
                t[-1].isalpha() and lo < int(t[:-1]) < hi for t in houses
            ):
                continue
            a, l = observations[lo]
            b, h = observations[hi]
            span = abs(h - l)
            if (
                not 3 <= span <= (150 if same else 70)
                or not 0.8 <= span / (hi - lo) <= 18
            ):
                continue
            if mouth and h <= l:
                continue
            if any(
                (v - lo) * (pos - l) * (h - l) < 0
                and abs(pos - l) > 12
                or (v - hi) * (pos - h) * (h - l) < 0
                and abs(pos - h) > 12
                for v, (_, pos) in observations.items()
            ):
                continue
            offset = l + (h - l) * (n - lo) / (hi - lo)
            ids = [a[0], b[0]]
            reason = "noi_suy_doc_ngo_cung_phia" if same else "noi_suy_doc_ngo_hai_phia"
            if lo in branches or hi in branches:
                if local and not consistent(observations, branches, lo, n, hi):
                    continue
                if bounded and not local and (span > 65 or path.length > 250):
                    continue
                reason = "noi_suy_doc_ngo_co_moc_ngach"
            elif (
                local
                and not same
                and hi - lo > 14
                and not consistent(observations, branches, lo, n, hi)
            ):
                continue
            kind = "alley_interpolation"
            ends = (a[-2:], b[-2:])
            break
        else:
            if local or not mouth or n > 30 or any(v < n for v in observations):
                return None
            # Source zero is the unique entrance, never the estimated address itself.
            hi = min(
                (v for v in observations if v > n and (v - n) % 2 == 0), default=None
            )
            if hi is None or hi > 36:
                return None
            b, span = observations[hi]
            if bounded and (path.length > 100 or span > 70):
                return None
            if not 3 <= span <= 100 or not 1 <= span / hi <= 12:
                return None
            if any(
                v > hi and pos + 10 < span or v < hi and pos - 10 > span
                for v, (_, pos) in observations.items()
            ):
                return None
            offset = span * n / hi
            ids = [f"way/{mouth[1]}", b[0]]
            reason = (
                "noi_suy_dau_ngo_va_ngach" if hi in branches else "noi_suy_tu_dau_ngo"
            )
            kind = "alley_mouth_estimate"
            ends = (mouth[0], b[-2:])
            l, h = 0, span
        point = path.interpolate(offset)
        xy = (round(point.x / 103960, 7), round(point.y / 110720, 7))
        code = self.geo.ward(*xy)
        if not code or not all(self.geo.ward(*a) == code for a in ends):
            return None
        segment = substring(path, min(l, h), max(l, h))
        original = sh.affinity.scale(
            segment, xfact=1 / 103960, yfact=1 / 110720, origin=(0, 0)
        )
        if not self.geo.wards[code].covers(original) or not region.covers(original):
            return None
        return result(kind, xy, ids, reason, span)


def access_layer(index, items):
    """One navigation aid per junction, without duplicating a company marker."""
    groups = {}
    seen = set()
    for item in items:
        loc = item["location"]
        if not loc or loc.get("method") != "alley" or loc.get("tier") != "R":
            continue
        sid = item["site_id"]
        if not sid or sid in seen:
            raise ValueError("Invalid or duplicate alley record")
        seen.add(sid)
        label = loc["label"]
        hit = index.entrance(label, loc["wkt"])
        if not hit:
            continue
        xy, parent, _ = hit
        ids = [
            f"way/{way}"
            for way, g in index.geo.roads.get(label, [])
            if f"way/{way}" in loc["osm_ids"] and g.distance(sh.Point(xy)) < 1e-7
        ]
        regions = index.geo.regions(item["dia_chi"])
        if not ids or len(regions) != 1 or not sh.contains_xy(regions[0][1], *xy):
            continue
        props = groups.setdefault(
            (canonical(label), xy),
            {
                "label": canonical(label),
                "precision": "alley_entrance_only",
                "verified": False,
                "ward_code": index.geo.ward(*xy),
                "parent_way": f"way/{parent}",
                "alley_ways": sorted(set(ids)),
                "site_ids": [],
            },
        )
        props["site_ids"].append(sid)
    features = []
    for (_, xy), props in sorted(groups.items()):
        props["site_ids"].sort()
        props["site_count"] = len(props["site_ids"])
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": xy},
                "properties": props,
            }
        )
    return {"type": "FeatureCollection", "attribution": CREDIT, "features": features}


def export_access(base, raw, output):
    if output.suffix.lower() != ".geojson" or output.exists():
        raise ValueError("Choose a new .geojson file for the navigation layer")
    data = access_layer(Alleys(Geography(raw), raw), rows(base))
    if not data["features"]:
        raise ValueError("No matched junctions")
    with NamedTemporaryFile(dir=output.parent, suffix=".tmp", delete=False) as staged:
        temp = Path(staged.name)
    try:
        temp.write_text(
            json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf8"
        )
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
    return {
        "junctions": len(data["features"]),
        "sites": sum(f["properties"]["site_count"] for f in data["features"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(export_access(args.base, args.raw, args.output))
