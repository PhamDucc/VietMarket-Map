"""Resolve explicit urban civic numbers with local OSM evidence only."""

import re
from collections import defaultdict

import shapely as sh
from company_map import before_ward, number_keys, observation, unsafe_address
from location_checks import LANE
from place_index import one_site
from toa_do import flat
from vn_address import street_key

BLOCK = re.compile(
    r"\b(?:nghách|ngõ|ngách|hẻm|kiệt|lô|thửa|căn|liền kề|tổ|xóm|thôn|km|"
    r"khu công nghiệp|khu đô thị|kđt|kcn|bên cạnh|đằng sau|cạnh|góc|đầu phố|cuối phố)\b"
    r"|[;/+&]|(?:\d[a-z]?\s*[-–—]\s*\d)|\b(?:và|hoặc|đến|tới)\s+(?:số\s*)?\d"
)
UNIT = re.compile(
    r"^(?:tầng|hầm|lầu|phòng|gian|quầy|ki[ -]?ốt|sảnh|tháp|toà|tòa|cao ốc|tttm|"
    r"trung tâm thương mại|chung cư|văn phòng|shop|p\.?\d+)\b"
)
MARKER = r"(?:(?:nhà\s+)?số(?:\s+nhà)?|sn\.?)\s*"
CIVIC = re.compile(rf"(?:{MARKER})?(0*[1-9]\d{{0,3}}[a-z]?)(?:\s*,\s*|\s+)([^,]+)")


def urban_key(address):
    """Strip leading unit labels only. A unit between number and street is ambiguous."""
    text = before_ward(address)
    if BLOCK.search(text) or unsafe_address(text):
        return None
    text = re.sub(r"(?:\s*,\s*)+", ", ", text).strip(" ,")
    # An explicit street or a second house number in the prefix is never discarded.
    if re.search(
        r"(?:^|, )(?:tầng|phòng|lầu|gian hàng)\s+\w+(?:, | )số\s+\d+[a-z]?,", text
    ):
        return None
    parts = text.split(", ")
    while len(parts) > 1 and UNIT.match(parts[0]):
        if re.search(r"\b(?:phố|đường|số|sn)\b", parts[0]):
            break
        if re.search(r"\b\d+[a-z]?\s+[^\W\d_]", parts[0]):
            return None
        parts.pop(0)
    core = ", ".join(parts)
    core = re.sub(r"^(?:tầng|phòng|gian hàng|lầu)\s+\w+\s+(?=số\b)", "", core)
    hit = CIVIC.fullmatch(core)
    if not hit or re.search(
        r"\d|\b(?:và|hoặc|số|tầng|lầu|tòa|toà|phòng|gian|cửa hàng)\b", hit[2]
    ):
        return None
    key = hit[1].lstrip("0"), street_key(hit[2])
    if not key[1] or LANE.search(key[1]) or re.match(r"^[a-z]\s", key[1]):
        return None
    parsed = number_keys(address)
    if any((n.lstrip("0"), road) != key for n, road in parsed):
        return None
    return key


def numbers_index(matcher):
    """Keep suffixes and merge all OSM spellings of the same zero-padded number."""
    result = defaultdict(list)
    for no, street in matcher.numbers:
        result[no.lstrip("0"), street].extend(matcher.numbers[no, street])
    return result


def words(s):
    return " " + re.sub("[^a-z0-9]+", " ", flat(s)).strip() + " "


# Distinctive labels only, checked in both the address and the current OSM object.
# A road name, a generic tower label, or a shared complex is insufficient.
NAMES = (
    "sky city tower a",
    "sky city tower b",
    "detech tower ii",
    "gelex",
    "vietcombank",
    "brg tower",
    "sun grand city ancora",
    "thong nhat complex",
    "the west tower",
    "the nine",
    "capital place",
    "vincom mega mall royal city",
    "vincom plaza bac tu liem",
    "taisei square",
    "charmvit",
    "sun red river",
    "ctm complex",
    "gold tower",
    "vincom pham ngoc thach",
    "udic riverside 1",
    "vincom center tran duy hung",
    "capital tower",
    "m5",
    "geleximco",
    "peakview",
    "27a1",
    "27a2",
    "27a3",
    "21b4",
    "21b5",
    "21b6",
    "21b7",
)


def named_match(matcher, candidates, text):
    matches = []
    for candidate in candidates:
        obj = matcher.landmarks.get(candidate[0])
        if not obj or not (obj[1] == "building" or tuple(obj[1:3]) == ("shop", "mall")):
            continue
        for label in obj[3]:
            tokens = words(label)
            if any(
                " " + name + " " in text and " " + name + " " in tokens
                for name in NAMES
            ):
                matches.append((candidate, label))
                break
    if len(matches) == 1:
        return matches[0]
    return None


def direct(matcher, numbers, address, key, region):
    """Resolve only a compact address cluster or an explicitly named building."""
    points = [p for p in numbers.get(key, []) if sh.contains_xy(region, *p[-2:])]
    if not points:
        return None
    text = words(before_ward(address))
    named = [name for name in NAMES if f" {name} " in text]
    if len(named) > 1:
        return None
    chosen = None if named else one_site(points)
    if chosen:
        label = f"{chosen[1]} {chosen[2]}"
        method, reason, limit = "local_number", "so_nha_pho_cung_ranh", 60
    else:
        match = named_match(matcher, points, text)
        if not match:
            return None
        chosen, label = match
        method, reason, limit = (
            "local_building",
            "toa_nha_cung_so_duong_phan_biet_theo_ten",
            120,
        )
    oid, _, _, x, y = chosen
    geo = matcher.geo
    code = geo.ward(x, y)
    distance, way = geo.nearest(key[1], (x, y))
    if not code or not way or distance > limit:
        return None
    if method == "local_number" and any(geo.ward(*p[-2:]) != code for p in points):
        return None
    return observation(
        "C",
        method,
        label,
        [oid],
        sh.Point(x, y),
        code,
        reason,
        street_id=way,
        distance_m=round(distance, 1),
    )
