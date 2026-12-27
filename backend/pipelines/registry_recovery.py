"""A final pass on unresolved registry addresses, never on reviews or existing pins."""

import re
from collections import defaultdict
from dataclasses import replace

import shapely as sh
from shapely.ops import nearest_points

from app.services.address_parts import fold
from pipelines.address_variants import normalized
from pipelines.house_brackets import along_road
from pipelines.local_access import anchor, cluster, segment
from pipelines.location_buildings import LICENSE, OSM
from pipelines.location_keys import Address, core, parse
from pipelines.location_match import Pin, meters
from pipelines.location_nearby import junction
from pipelines.spatial_evidence import tight


def unit_number(address):
    # Preserve punctuation and unit descriptions that core() may discard.
    value = fold(address)
    labels = list(re.finditer(r"\bso\s*:?\s*\d+", value))
    if not labels:
        return False
    return bool(
        re.search(
            r"\b(?:(?<!toa nha van )phong|ki[ -]?ot|gian hang|quay|lo|o|can(?: ho)?|tang|lau|thap|toa|biet thu|lien ke|cum|to|khu|day|block|bt|lk|thua(?: dat)?|tdp|to dan pho|shop|nha xuong)\s*[:.,-]?\s*$",
            value[: labels[-1].start()],
        )
    )


def explicit_number(address):
    """Accept one explicit terminal street address even after a building description."""
    if unit_number(address):
        return None
    text = core(address)
    if "/" in text or re.search(r"\d\s*[-&+]\s*\d|\b(?:km|thua|hem|tdp|to dan pho|thon|xom)\b", text):
        return None
    text = re.sub(r"\b(ngo|ngach) so ", r"\1 ", text)
    text = re.sub(r"\b(ngo|ngach)(\d+)\b", r"\1 \2", text)
    text = re.sub(r"^(\d{1,3}) ([a-z]) (?=duong |pho |ngo )", r"\1\2 ", text)
    m = re.search(r"\bso (\d{1,4}[a-z]? (?:duong |pho )?[a-z][a-z ]+)$", text)
    if m and not re.search(r"\b(?:so|ngo|ngach|duong|pho)\b", text[: m.start()]):
        text = m[1]
    k = parse(text) or normalized(address)
    if not k or not re.fullmatch(r"[1-9]\d{0,2}[a-z]?|1\d{3}", k.house):
        return None
    if k.alley and not re.fullmatch(r"[1-9]\d{0,2}[a-z]?|1\d{3}", k.alley):
        return None
    if re.search(
        r"\b(?:kdt|tdp|tang|du an|phong|chung cu|toa nha|to dan pho|khu do thi|khu dat)\b", k.street
    ):
        return None
    return k


def route_hint(address, lines):
    """Only use a named route in the address. Never split glued house or lane digits."""
    text = core(address)
    if len(re.findall(r"\b(?:duong|pho) ", text)) > 1 or re.search(
        r"\b(?:km|quoc lo|tinh lo|lien xa|duong so)\b", text
    ):
        return None
    # Trailing annotations are not part of the street name.
    text = re.split(r" (?:tdp |to dan pho |to \d+ |khu do thi |kdt |khu dtm )", text)[0]
    named = re.search(r"\b(?:duong|pho) ([a-z][a-z0-9 ]+)$", text)
    words = text.split()
    names = [named[1]] if named else [" ".join(words[-n:]) for n in range(2, min(len(words), 6) + 1)]
    valid = [name for name in names if ("", name) in lines and len(name) >= 3]
    if not valid:
        return None
    street = valid[-1]
    before = text[: -len(street)].rstrip()
    if not named and unit_number(address):
        return None
    if not named and not re.fullmatch(
        r"(?:so )?\d+[a-z]?|.*\b(?:ngo|ngach|hem|so) \d+[a-z]?|\d+[a-z]?/\d+[a-z]?", before
    ):
        return None
    lane = re.search(r"\bngo (?:so )?([1-9]\d{0,3}[a-z]?)(?: duong| pho)?$", before)
    return (lane[1] if lane else "", street), bool(re.search(r"\b(?:ngo|ngach|hem)\b|/", before))


def local_axis(site, street, roads):
    """Do not let tiny boundary slivers or a second disjoint road select a ward."""
    poly = roads.geo.bound(site.district)
    if poly is None:
        return None
    parts = [
        (i, line.intersection(poly)) for i, line in roads.lines.get(("", street), []) if line.intersects(poly)
    ]
    if not parts:
        return None
    joined = sh.union_all([p for _, p in parts])
    if joined.geom_type not in ("LineString", "MultiLineString") or joined.length < 0.00045:
        return None
    if joined.buffer(0.00026).geom_type != "Polygon":
        return None
    mid = nearest_points(joined, joined.centroid)[0]
    xy = mid.x, mid.y
    if any(meters(xy, p) > 450 for p in sh.get_coordinates(joined)):
        return None
    ward = roads.geo.ward(xy)
    if not ward:
        return None
    boundary = roads.geo.tree.geometries[roads.geo.codes.index(ward)]
    if not boundary.buffer(0.00008).covers(joined):
        return None
    pin = Pin(
        ", ".join(sorted(i for i, _ in parts)),
        "osm_road",
        "Đoạn đường OSM",
        street,
        ward,
        xy,
        0.15,
        OSM,
        LICENSE,
    )
    return ("local_road", pin, [pin]) if roads.geo.accepts(site, pin) else None


class Recovery:
    def __init__(self, roads, evidence, index, trusted):
        self.roads = roads
        self.e = evidence
        self.trusted = defaultdict(list)
        for p in trusted:
            k = explicit_number(p.address)
            if k:
                self.trusted[k].append(
                    replace(
                        p, score=0.6, name="Mốc danh bạ cùng địa chỉ", license="Tham chiếu danh bạ nội bộ"
                    )
                )
        for k, pins in index.items():
            if ("", k.street) not in roads.lines and (k.alley, k.street) not in roads.lines:
                continue
            for p in pins:
                if p.score >= 0.5:
                    evidence.numbers[k].append(p)
                    if not k.sub:
                        evidence.routes[k.alley, k.street].append(p)

    def find(self, site):
        if not site.address or self.roads.geo.bound(site.district) is None:
            return None
        key = explicit_number(site.address)
        e = self.e
        if key:
            hits = e.local(site, e.numbers.get(key, []) + self.trusted.get(key, []))
            if hits:
                pin = tight(hits, 20)
                if not pin:
                    return None
                return ("shared" if pin.layer == "base" else "precise"), pin, hits
        if not site.district[0].startswith(("phuong ", "thi tran ")):
            return None
        if key and not key.sub:
            if key.house[-1].isalpha():
                base = key._replace(house=key.house[:-1])
                hits = e.local(site, e.numbers.get(base, []))
                if hits:
                    pin = tight(hits, 25)
                    return ("adjacent", pin, hits) if pin else None
            ref = along_road(site, key, self.roads, e, split=True) or anchor(site, key, e)
            if ref:
                return ref
        parsed = route_hint(site.address, self.roads.lines)
        if not parsed:
            return None
        route, child = parsed
        lane, street = route
        if lane:
            cross = junction(site, lane, street, self.roads)
            if cross:
                return "junction", cross, [cross]
            ref = segment(site, route, self.roads) or cluster(site, route, e)
            if ref:
                return ref
            if lane.isdigit() and int(lane) < 2000:
                parent = Address(lane, "", "", street)
                hits = e.local(site, e.numbers.get(parent, []))
                if hits:
                    p = tight(hits, 25)
                    return ("frontage", p, hits) if p else None
                ref = anchor(site, parent, e)
                if ref:
                    return "frontage", ref[1], ref[2]
        if key and key.street == street and not key.alley and not child and key.house.isdigit():
            # A numbered lane is a street landmark, never evidence of an exact house number.
            for delta in (0, 2, 4):
                entries = [
                    p
                    for n in sorted({int(key.house) - delta, int(key.house) + delta})
                    if n > 0 and (p := junction(site, str(n), street, self.roads))
                ]
                if entries:
                    p = tight(entries, 35)
                    return ("junction", p, entries) if p else None
        main = ("", street)
        ref = (
            segment(site, main, self.roads) or local_axis(site, street, self.roads) or cluster(site, main, e)
        )
        if ref and child:
            return "parent", ref[1], ref[2]
        return ref


def recover_missing(run, roads, extra, index):
    from pipelines.location_confidence import Match, baseline

    unresolved = set(run.sites) - run.live.keys() - run.new.keys() - run.held.keys() - run.audit.keys()
    trusted = (baseline(r) for r in run.live.values() if r["lop"] in {"A", "V"})
    engine = Recovery(roads, extra, index, trusted)
    count = 0
    for sid in sorted(unresolved):
        site = run.sites[sid]
        result = engine.find(site)
        if not result:
            continue
        method, pin, support = result
        if not roads.geo.accepts(site, pin):
            raise ValueError("Recovered point outside declared geography")
        score = 0.65 if method in {"shared", "precise"} else 0.45 if method == "linear" else 0.16
        run.new[sid] = Match(pin, method, min(pin.score, score), tuple(sorted({p.rid for p in support})))
        run.reasons["no_match"] -= 1
        count += 1
    run.inputs["recovered"] = count
