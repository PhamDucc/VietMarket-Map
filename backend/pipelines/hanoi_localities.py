"""Small, district-qualified supplement for communes with sparse OSM addresses."""

import gzip
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import shapely as sh

from app.services.address_parts import clean, fold

# Only whole units (no split or residual areas). Article 1, NQ 1656/NQ-UBTVQH15.
# https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-quyet-so-1656-nq-ubtvQH15-sap-xep-cac-dvhc-cap-xa-cua-thanh-pho-ha-noi-nam-2025-119250616192433872.htm
# Old commune labels are scoped to their old district. This is a supplement, not a national crosswalk.
UNITS = (
    ("00385", 125, "Huyện Sóc Sơn", "Bắc Sơn|Hồng Kỳ|Nam Sơn|Trung Giã"),
    ("00430", 123, "Huyện Sóc Sơn", "Bắc Phú|Đức Hòa|Kim Lũ|Tân Hưng|Việt Long|Xuân Giang|Xuân Thu"),
    ("08980", 119, "Huyện Mê Linh", "Chu Phan|Hoàng Kim|Liên Mạc"),
    ("09616", 89, "Thị xã Sơn Tây", "Kim Sơn|Sơn Đông"),
    ("09895", 98, "Huyện Quốc Oai", "Thạch Thán|Sài Sơn"),
    # Nghĩa Hương + Liệp Tuyết became Liệp Nghĩa in NQ 1286/NQ-UBTVQH15.
    # https://xaydungchinhsach.chinhphu.vn/nghi-quyet-so-1286-nq-ubtvqh15-ve-viec-sap-xep-don-vi-hanh-chinh-cap-xa-cua-thanh-pho-ha-noi-119241122151657096.htm
    ("09910", 100, "Huyện Quốc Oai", "Cấn Hữu|Liệp Nghĩa|Tuyết Nghĩa|Nghĩa Hương|Liệp Tuyết"),
    ("09931", 99, "Huyện Quốc Oai", "Cộng Hòa|Đồng Quang|Hưng Đạo"),
    ("09952", 101, "Huyện Quốc Oai", "Đông Yên|Hòa Thạch|Phú Mãn"),
    ("09982", 94, "Huyện Thạch Thất", "Cần Kiệm|Đồng Trúc"),
    ("10045", 77, "Huyện Chương Mỹ", "Thị trấn Xuân Mai|Nam Phương Tiến|Thủy Xuân Tiên"),
    ("10096", 79, "Huyện Chương Mỹ", "Hòa Phú|Đồng Lạc|Hồng Phú|Thượng Vực|Văn Võ"),
    ("10114", 64, "Huyện Thanh Oai", "Thị trấn Kim Bài|Đỗ Động|Kim An|Phương Trung|Thanh Mai"),
    ("10144", 66, "Huyện Thanh Oai", "Mỹ Hưng|Thanh Thùy|Thanh Văn|Tam Hưng"),
    ("10180", 67, "Huyện Thanh Oai", "Cao Xuân Dương|Hồng Dương|Liên Châu|Tân Ước|Dân Hòa"),
    ("10210", 59, "Huyện Thường Tín", "Hà Hồi|Hồng Vân|Liên Phương|Vân Tảo"),
    (
        "10273",
        60,
        "Huyện Phú Xuyên",
        "Thị trấn Phú Minh|Thị trấn Phú Xuyên|Hồng Thái|Minh Cường|Nam Phong|Nam Tiến|Quang Hà|Văn Tự",
    ),
    ("10330", 62, "Huyện Phú Xuyên", "Tân Dân|Châu Can|Phú Yên|Vân Từ|Chuyên Mỹ"),
    ("10354", 68, "Huyện Ứng Hòa", "Thị trấn Vân Đình|Cao Sơn Tiến|Phương Tú|Tảo Dương Văn"),
    ("10369", 69, "Huyện Ứng Hòa", "Hoa Viên|Liên Bạt|Quảng Phú Cầu|Trường Thịnh"),
    (
        "10402",
        71,
        "Huyện Ứng Hòa",
        "Đại Cường|Đại Hùng|Đông Lỗ|Đồng Tân|Kim Đường|Minh Đức|Trầm Lộng|Trung Tú",
    ),
    # NQ 1286 merged the former Hòa Xá, Vạn Thái, Hòa Nam into Thái Hòa.
    ("10417", 70, "Huyện Ứng Hòa", "Hòa Phú|Thái Hòa|Bình Lưu Quang|Phù Lưu|Hòa Xá|Vạn Thái|Hòa Nam"),
    ("10441", 72, "Huyện Mỹ Đức", "Thị trấn Đại Nghĩa|An Phú|Đại Hưng|Hợp Thanh|Phù Lưu Tế"),
    ("10465", 73, "Huyện Mỹ Đức", "Phùng Xá|An Mỹ|Hợp Tiến|Lê Thanh|Xuy Xá|Hồng Sơn"),
    ("10489", 75, "Huyện Mỹ Đức", "An Tiến|Hùng Tiến|Vạn Tín|Hương Sơn"),
)


def accented(value: str) -> str:
    # Normalize tone mark placement only. Văn Tự and Vân Từ must remain distinct.
    return clean(value).replace("hoà", "hòa").replace("thuỷ", "thủy")


def locality_parts(address: str) -> tuple[str, str]:
    parts = [accented(x) for x in address.split(",") if x.strip()]
    if parts and parts[-1] in ("việt nam", "vn"):
        parts.pop()
    if not parts or parts.pop() not in ("hà nội", "thành phố hà nội", "tp. hà nội", "tp hà nội"):
        return "", ""
    if len(parts) >= 2 and parts[-1].startswith(("huyện ", "thị xã ")):
        return parts[-2], parts[-1]
    return (parts[-1] if parts else ""), ""


def old_names() -> dict[tuple[str, str], tuple[str, int]]:
    result: dict[tuple[str, str], tuple[str, int]] = {}
    for code, clause, district, names in UNITS:
        for name in names.split("|"):
            old = name if name.startswith("Thị trấn ") else "Xã " + name
            key = (accented(old), accented(district))
            if key in result:
                raise ValueError("Ambiguous former locality")
            result[key] = (code, clause)
    return result


WHOLE = old_names()
PARK = "khu công nghệ cao hòa lạc"

Place = tuple[str, str, float, float]


def village_keys(address: str, old: str) -> set[str]:
    """Use complete village tokens only. A numbered hamlet also needs its former commune."""
    result = set()
    for part in accented(address).split(","):
        m = re.search(r"\b(?:làng|thôn|dốc)\s+([^,;]+)$", part.strip())
        if not m:
            continue
        label = m[1].strip()
        if label.isdecimal():
            result.add(f"thôn {label} xã {old}")
        elif len(label.split()) >= 2:
            result.add("thôn " + label)
    return result


def locality_key(address: str) -> tuple[str, int, str] | None:
    key = locality_parts(address)
    if group := WHOLE.get(key):
        return (*group, key[0].removeprefix("xã ").removeprefix("thị trấn "))
    # Thach Hoa split. Only the specifically named park can be used as a landmark.
    if key in {("xã thạch hòa", "huyện thạch thất"), ("xã hòa lạc", "")} and re.search(
        r"\bkhu (?:cong nghe cao|cnc) hoa lac\b", fold(address)
    ):
        return "09988", 96, PARK
    return None


def read_places(
    raw: Path, wards: dict[str, Any], records: list[tuple[str, str, str]]
) -> dict[tuple[str, str], Place]:
    """Match OSM place names first, then a unique named local market, town hall or craft village."""
    lookup = defaultdict(set)
    for (name, _), (code, _) in WHOLE.items():
        lookup[name.removeprefix("xã ").removeprefix("thị trấn ")].add(code)
    lookup[PARK].add("09988")
    for _, address, _ in records:
        if (eligible := locality_key(address)) and eligible[2] != PARK:
            for village in village_keys(address, eligible[2]):
                lookup[village].add(eligible[0])
    possible: dict[tuple[str, str], set[tuple[str, str, float, float]]] = defaultdict(set)
    other: dict[tuple[str, str], set[tuple[str, str, float, float]]] = defaultdict(set)
    with gzip.open(raw / "hanoi_landmarks.jsonl.gz", "rt", encoding="utf8") as stream:
        for line in stream:
            oid, kind, category, names, _, _, x, y = json.loads(line)
            if not names or not re.fullmatch(r"(?:node|way)/[1-9]\d*", oid):
                continue
            label = names[0]
            key = accented(label)
            targets = possible
            if (kind, category) == ("landuse", "industrial") and key == PARK:
                pass
            elif kind == "place" and category in {"town", "hamlet", "village"}:
                key = key.removeprefix("thị trấn ").removeprefix("xã ")
                short = key.removeprefix("thôn ").removeprefix("làng ")
                for code in lookup.get("thôn " + short, ()):
                    if code in wards and sh.contains_xy(wards[code], x, y):
                        possible[code, "thôn " + short].add((oid, label, x, y))
            elif (
                kind == "amenity"
                and category in {"community_centre", "place_of_worship"}
                and key.startswith(("đình làng ", "nhà văn hóa thôn "))
            ):
                key = key.replace("đình làng ", "thôn ", 1).removeprefix("nhà văn hóa ")
                targets = other
            elif (kind, category) == ("amenity", "marketplace") and key.startswith("chợ "):
                key = key.removeprefix("chợ ")
                targets = other
            elif (kind, category) == ("office", "government") and key.startswith(
                ("ubnd xã ", "ủy ban nhân dân xã ")
            ):
                key = key.removeprefix("ubnd xã ").removeprefix("ủy ban nhân dân xã ")
                targets = other
            elif (kind, category) == ("tourism", "attraction") and key.startswith("làng làm hương thẻ "):
                key = key.removeprefix("làng làm hương thẻ ")
                targets = other
            elif (kind, category) == ("tourism", "attraction") and key.startswith("làng điêu khắc gỗ "):
                key = "thôn " + key.removeprefix("làng điêu khắc gỗ ")
                targets = other
            else:
                continue
            for code in lookup.get(key, ()):
                if code in wards and sh.contains_xy(wards[code], x, y):
                    targets[code, key].add((oid, label, x, y))
    for place_key, values in other.items():
        possible.setdefault(place_key, values)
    return {key: next(iter(v)) for key, v in possible.items() if len(v) == 1}


def sample(
    records: list[tuple[str, str, str]], places: dict[tuple[str, str], tuple[str, str, float, float]]
) -> list[tuple[Any, ...]]:
    """Prefer real OSM localities. Limit to five distinct businesses for each outlying commune."""
    groups = defaultdict(list)
    for sid, address, identity in records:
        if not (key := locality_key(address)):
            continue
        code, clause, old = key
        villages = {places[code, k] for k in village_keys(address, old) if (code, k) in places}
        hit = next(iter(villages)) if len(villages) == 1 and old != PARK else places.get((code, old))
        if not hit and clause == 96:
            continue
        groups[code].append((hit is None, sid, identity, clause, hit))
    result = []
    for code, options in sorted(groups.items()):
        seen = set()
        for _, sid, identity, clause, hit in sorted(options):
            if not identity or identity in seen:
                continue
            seen.add(identity)
            oid, label, x, y = hit or (None, None, None, None)
            result.append((sid, code, clause, oid, label, x, y))
            if len(seen) == 5:
                break
    return result
