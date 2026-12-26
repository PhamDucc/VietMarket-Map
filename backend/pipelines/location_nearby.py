"""Secondary offline hints. Never convert a neighbouring number into a house match."""

import re
from dataclasses import replace
from typing import Any

import shapely as sh

from app.services.address_parts import fold
from pipelines.location_buildings import LICENSE, OSM
from pipelines.location_corridors import Corridors
from pipelines.location_keys import Address, core, parse
from pipelines.location_match import Pin, Site, meters
from pipelines.location_sources import Index


def explicit_key(address: str) -> Address | None:
    # Strip only unit annotations; never guess the order of slash-separated numbers.
    text = core(address)
    # Explicit terminal street number in a separate component after a unit description.
    parts = re.split(r"\s*[,;]\s*", fold(address))
    prefix_parts = []
    for part in parts:
        if re.match(r"^(?:phuong |xa |quan |huyen |thanh pho |ha noi$|viet nam$)", part):
            break
        if part:
            prefix_parts.append(part)
    if len(prefix_parts) > 1:
        head = " ".join(prefix_parts[:-1])
        end = prefix_parts[-1]
        if (
            re.match(r"^(?:(?:so nha|nha so|so|sn) \d{1,4}[a-z]? |\d{1,4}[a-z]? (?:pho|duong) )", end)
            and not re.search(r"\b(?:ngo|ngach|hem|pho|duong|so|thua|km)\b", head)
            and re.search(
                r"\b(?:toa|chung cu|phong|can|tang|thap|villa|shop|kdt|building|tower|plaza|trung tam|van phong)\b",
                head,
            )
        ):
            text = core(end)
    if re.search(r"[/;]|\d\s*[-–&+]\s*\d|\b(?:lo|thua|hem|ngo so|km)\b", text):
        return None
    named = re.fullmatch(
        r"(?:trung tam|tttm|toa nha|khu do thi|toa thap|cao oc|chung cu|thap|building) (?:[a-z][a-z0-9 ]{2,55}? )?(?:so )?(\d{1,4}[a-z]? (?:pho |duong )?[a-z][a-z ]+)",
        text,
    )
    if named and not re.search(r"\b(?:ngo|ngach|duong|pho|\d+)\b", text[: named.start(1)]):
        text = named[1]
    text = re.sub(r"\s*\(tang \d+[a-z]?\)$", "", text)
    prefix = re.fullmatch(
        r"(?:tang|phong|van phong|can ho|toa nha|nha|thap) .{1,60}?\bso (\d+[a-z]? .+)", text
    )
    if prefix and not re.search(r"\b(?:ngo|ngach|duong|pho|so)\b", text.split(" so ")[0]):
        text = prefix[1]
    text = re.sub(r"^(\d+[a-z]?)\s*[-–]\s*(?=ngo |pho |duong )", r"\1 ", text)
    text = re.sub(r"\b(ngo|ngach)\s*(\d+)(?= )", r"\1 \2", text)
    return parse(text)


def nearby(site: Site, key: Address, index: Index, roads: Corridors) -> Pin | None:
    if not key.house.isdigit() or key.sub or not 0 < int(key.house) < 2000 or len(key.street) < 4:
        return None
    lines = roads.lines.get((key.alley, key.street), [])
    if not lines:
        return None
    anchors = []
    for delta in (-4, -2, 2, 4):
        number = int(key.house) + delta
        if number <= 0:
            continue
        for p in index.get(key._replace(house=str(number)), []):
            if not roads.geo.accepts(site, p):
                continue
            if not any(line.distance(sh.Point(p.xy)) <= 0.00028 for _, line in lines):
                return None
            anchors.append((abs(delta), p))
    if not anchors:
        return None
    # Reject a dispersed set, including conflicting POI numbers.
    _, ref = min(anchors, key=lambda a: (a[0], -a[1].score, a[1].rid))
    if any(p.ward != ref.ward or meters(p.xy, ref.xy) > 60 for _, p in anchors):
        return None
    return replace(ref, layer="nearby", score=0.32, name="Mốc số nhà lân cận", address=ref.address)


def junction(site: Site, alley: str, street: str, roads: Corridors) -> Pin | None:
    if not alley or len(street) < 4:
        return None
    lanes = roads.lines.get((alley, street), [])
    main = roads.lines.get(("", street), [])
    if not lanes or not main:
        return None
    hits: list[tuple[str, Any]] = []
    for lid, lane in lanes:
        for rid, road in main:
            if not lane.intersects(road):
                continue
            point = lane.intersection(road)
            if point.geom_type != "Point":
                return None
            hits.append((lid + " / " + rid, point))
    if not hits:
        return None
    rid, point = min(hits, key=lambda h: h[0])
    xy = (point.x, point.y)
    if any(meters(xy, (p.x, p.y)) > 18 for _, p in hits):
        return None
    ward = roads.geo.ward(xy)
    if not ward:
        return None
    pin = Pin(
        rid, "junction", "Giao ngõ với đường chính", f"Ngõ {alley} {street}", ward, xy, 0.3, OSM, LICENSE
    )
    return pin if roads.geo.accepts(site, pin) else None


def fallback(site: Site, index: Index, roads: Corridors, prior: dict, live: dict) -> Pin | None:
    key = site.key or explicit_key(site.address)
    if key:
        earlier = prior.get((key, site.district), [])
        if earlier:
            anchors = [p for p in earlier if live[p.rid]["lop"] in {"A", "V"} and roads.geo.accepts(site, p)]
            if not anchors:
                return None
            ref = min(anchors, key=lambda p: (live[p.rid]["lop"] != "V", p.rid))
            if any(p.ward != ref.ward or meters(p.xy, ref.xy) > 12 for p in earlier):
                return None
            if any(meters(p.xy, ref.xy) > 12 for p in index.get(key, []) if roads.geo.accepts(site, p)):
                return None
            return replace(
                ref,
                layer="shared",
                name="Mốc danh bạ cùng địa chỉ",
                score=0.65,
                license="Tham chiếu danh bạ nội bộ",
            )
        if not site.key:
            found = [p for p in index.get(key, []) if roads.geo.accepts(site, p)]
            if found:
                p = max(found, key=lambda x: (x.score, x.rid))
                if any(q.ward != p.ward or meters(q.xy, p.xy) > 15 for q in found):
                    return None
                return replace(p, layer="unit", score=min(0.7, p.score))
        pin = nearby(site, key, index, roads) or junction(site, key.alley, key.street, roads)
        if pin:
            return pin
    # Require an explicit numbered lane at the end, never infer one from a long digit string.
    text = core(site.address)
    if "/" in text or len(re.findall(r"\bngo \d", text)) > 1:
        return None
    m = re.search(r"(?:^| )ngo (\d{1,4}[a-z]?) (?:duong |pho )?([a-z0-9 ]+)$", text)
    if m:
        pin = roads.lookup(site.district, m[1], m[2])
        if pin and roads.geo.accepts(site, pin):
            return pin
        return junction(site, m[1], m[2], roads)
    # Only an explicit named street, confined to one short continuous local segment.
    if (
        not re.search(r"\b(?:ngo|ngach|hem|km|quoc lo|tinh lo)\b", text)
        and len(re.findall(r"\b(?:duong|pho) ", text)) == 1
    ):
        street = re.search(r"\b(?:duong|pho) ([a-z][a-z0-9 ]{3,})$", text)
        if street:
            pin = roads.lookup(site.district, "", street[1])
            if pin and roads.geo.accepts(site, pin):
                return pin
    return None
