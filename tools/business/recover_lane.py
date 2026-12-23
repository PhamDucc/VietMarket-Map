"""Resolve a missing slash only as a hypothesis, keeping the original registry string."""

import re

import shapely as sh
from alley_points import canonical
from company_map import before_ward, observation
from lane_address import compressed, lane_key
from location_checks import OLD
from toa_do import flat


def district_number(address, graph, regions, ward_names):
    """Resolve a repeated historic name only with a complete civic tag and district check."""
    key = lane_key(address)
    suffix = OLD.search(address)
    if not key or not suffix or len(regions) < 2:
        return None
    district = flat(suffix[0].split(",")[-1].strip())
    number, label = key
    tagged = graph.houses.get(label, {}).get(number, [])
    if len(tagged) != 1 or not district.startswith("quan "):
        return None
    oid, x, y = tagged[0]
    code = graph.geo.ward(x, y)
    if not code or flat(ward_names.get(code, "")) != "phuong " + district[5:]:
        return None
    matches = [(rid, area) for rid, area in regions if sh.contains_xy(area, x, y)]
    if len(matches) != 1:
        return None
    rid, area = matches[0]
    aliases = [
        k
        for k in graph.aliases.get(label, (label,))
        if any(area.intersects(g) for _, g in graph.geo.roads.get(k, ()))
    ]
    if len(aliases) != 1:
        return None
    distance, way = graph.geo.nearest(aliases[0], (x, y))
    if (
        not way
        or distance > 15
        or not any(
            k == way and area.intersects(line)
            for k, line in graph.geo.roads.get(aliases[0], ())
        )
    ):
        return None
    return area, observation(
        "E",
        "alley_number",
        f"{number} {label}",
        [oid],
        sh.Point(x, y),
        code,
        "so_nha_ngo_trung_ten_phuong_khop_quan",
        street_id=way,
        historic_id=rid,
        distance_m=round(distance, 1),
    )


def guide_only(address):
    """An ambiguous room number can identify a lane, never a civic number."""
    text = before_ward(address)
    if not re.match(r"^(?:tầng|lầu)\b", text):
        return False
    return not re.match(
        r"^(?:tầng|lầu) \d+[a-z]?,\s+số (?:nhà \d+|\d{1,2})[a-z]?,?\s+(?:ngõ|ngách|hẻm)\b",
        text,
    )


def resolve(address, network, region):
    # A leading floor does not identify a different house. Preserve the full source in output.
    address = re.sub(
        r"^(?:tầng|lầu) \d+[a-z]?,?\s+(?=số\b)", "", address, flags=re.IGNORECASE
    )
    address = re.sub(
        r"(?<=\d),?\s+(?:tổ(?: dân phố)?|tdp) \d+,?\s+(?=đường |phố )",
        " ",
        address,
        flags=re.IGNORECASE,
    )
    key = lane_key(address)
    if key:
        return (*key, False)
    parts = compressed(address)
    if not parts:
        return None
    match = re.match(
        r"^(?:(?:số(?: nhà)?|nhà(?: số)?)\s*)?0*([1-9]\d{0,3}[a-z]?),?\s+(?:ngách|hẻm)\b",
        before_ward(address),
    )
    if not match:
        return None
    label = network.hint(parts, region)
    if not label:
        return None
    # A literal lane could also exist, in which case inserting a slash is unsafe.
    raw = canonical(" ".join(parts))
    if any(
        region.intersects(line)
        for key in network.aliases.get(raw, (raw,))
        for _, line in network.geo.roads.get(key, [])
    ):
        return None
    return match[1], label, True
