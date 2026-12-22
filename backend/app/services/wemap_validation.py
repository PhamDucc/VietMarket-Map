"""Validate WeMap address candidates offline (always unverified, review-only)."""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

_OA_TONE = {"à": "òa", "á": "óa", "ả": "ỏa", "ã": "õa", "ạ": "ọa"}
_OE_TONE = {"è": "òe", "é": "óe", "ẻ": "ỏe", "ẽ": "õe", "ẹ": "ọe"}
_UY_TONE = {"ỳ": "ùy", "ý": "úy", "ỷ": "ủy", "ỹ": "ũy", "ỵ": "ụy"}

_OA_RE = re.compile(r"o([àáảãạ])(?![^\W\d_])")
_OE_RE = re.compile(r"o([èéẻẽẹ])(?![^\W\d_])")
_UY_RE = re.compile(r"(?<!q)u([ỳýỷỹỵ])(?![^\W\d_])")

_SLASH_SPACE_RE = re.compile(r"\s*/\s*")
_UNIT_PREFIX_RE = re.compile(
    r"^(?:tầng|lầu|phòng|số\s+phòng|số\s+tầng|số\s+căn|căn(?:\s+hộ)?|ki[\s-]?ốt|"
    r"gian(?:\s+hàng)?|sảnh|khối|tháp|tòa(?:\s+nhà)?|cao\s+ốc|chung\s+cư|"
    r"văn\s+phòng|vp|p\.\s*\d+[a-z]?|lô\s+[a-z0-9]+|block|mặt\s+bằng)\b"
)
_BUILDING_WORD_RE = re.compile(
    r"\b(?:tower|building|plaza|center|centre|complex|mall|landmark|residence|"
    r"residences|hotel|palace|office|tòa\s+nhà|chung\s+cư|cao\s+ốc|tttm)\b"
)
_ADMIN_RE = re.compile(
    r"^(?:phường|xã(?!\s+đàn\b)|thị\s+trấn|quận|huyện|thị\s+xã|thành\s+phố|"
    r"tp\.?\s|tp$|p\.(?!\s*\d)\s*|q\.\s*|hà\s+nội|việt\s+nam|"
    r"ba\s+đình|hoàn\s+kiếm|tây\s+hồ|long\s+biên|cầu\s+giấy|đống\s+đa|"
    r"hai\s+bà\s+trưng|hoàng\s+mai|thanh\s+xuân|hà\s+đông|nam\s+từ\s+liêm|bắc\s+từ\s+liêm)\b"
)
_STREET_PREFIX_RE = re.compile(r"^(?:đường\s+phố|đại\s+lộ|đường|phố|đ\.|d\.)\s+")
_ALLEY_TOKEN_RE = re.compile(r"^(hẻm|ngách|ngõ)\s+(\d{1,4}[a-z]?(?:/\d{1,4}[a-z]?){0,2})(?:\s+(.*)|$)")
_HOUSE_TOKEN_RE = re.compile(r"^(?:số(?:\s+nhà)?\s+)?(\d{1,5}[a-z]?(?:/\d{1,5}[a-z]?){0,3})(?:\s+(.*)|$)")
_KW_DIGIT_RE = re.compile(r"\b(số(?:\s+nhà)?|tầng|lầu|phòng|ngõ|ngách|hẻm)(?=\d)")
_LEADING_ZEROS_RE = re.compile(r"^0+(\d)")
_PUNCT_RE = re.compile(r"[.;:()]+")


@dataclass(frozen=True, slots=True)
class _ParsedAddress:
    house: str
    alleys: tuple[str, ...]
    street: str


def _nfc(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def _normalize_vn_tones(text: str) -> str:
    text = _OA_RE.sub(lambda m: _OA_TONE[m.group(1)], text)
    text = _OE_RE.sub(lambda m: _OE_TONE[m.group(1)], text)
    return _UY_RE.sub(lambda m: _UY_TONE[m.group(1)], text)


def _fold(text: str) -> str:
    return " ".join(
        "".join(
            ch
            for ch in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
            if not unicodedata.combining(ch)
        ).split()
    )


def _norm_number(raw: str) -> str:
    cleaned = _SLASH_SPACE_RE.sub("/", raw.strip().lower())
    parts = [_LEADING_ZEROS_RE.sub(r"\1", p) for p in cleaned.split("/")]
    return "/".join(parts)


def _normalize_segment(seg: str) -> str:
    s = _normalize_vn_tones(_nfc(seg).lower())
    s = _SLASH_SPACE_RE.sub("/", s)
    s = _KW_DIGIT_RE.sub(r"\1 ", s)
    s = _PUNCT_RE.sub(" ", s)
    return " ".join(s.split())


def _is_unit_or_building(seg: str) -> bool:
    if re.search(r"\b(?:ngõ|ngách|hẻm)\b", seg) or re.match(r"^số(?:\s+nhà)?\s+\d", seg):
        return False
    if _UNIT_PREFIX_RE.match(seg):
        return True
    return bool(_BUILDING_WORD_RE.search(seg) and not re.match(r"^(?:đường|phố|đ\.|\d)", seg))


def _canonical_alleys(alleys: list[tuple[str, str]]) -> tuple[str, ...]:
    ngo = ""
    ngach = ""
    hem = ""
    for kind, raw_id in alleys:
        aid = _norm_number(raw_id)
        if kind == "ngõ":
            ngo = aid
        elif kind == "ngách":
            ngach = aid
        elif kind == "hẻm":
            hem = aid

    if ngach and not ngo and ngach.count("/") == 1:
        ngo, ngach = ngach.split("/", 1)
    elif ngach and ngo and ngach.startswith(f"{ngo}/") and ngach.count("/") == 1:
        ngach = ngach.split("/", 1)[1]

    out: list[str] = []
    if ngo:
        out.append(f"ngo {ngo}")
    if ngach:
        out.append(f"ngach {ngach}")
    if hem:
        out.append(f"hem {hem}")
    return tuple(out)


def _strip_street(text: str) -> str:
    s = text.strip()
    while True:
        updated = _STREET_PREFIX_RE.sub("", s, count=1).strip()
        if updated == s:
            break
        s = updated
    return _fold(s)


def _parse_address(raw: str) -> _ParsedAddress:
    cleaned = _nfc(raw)
    if not cleaned:
        return _ParsedAddress("", (), "")

    segments = [_normalize_segment(p) for p in cleaned.split(",")]
    segments = [p for p in segments if p]
    if not segments:
        return _ParsedAddress("", (), "")

    admin_idx = len(segments)
    for i, seg in enumerate(segments):
        folded = _fold(seg)
        if _ADMIN_RE.match(seg) or folded in {"ha noi", "viet nam"}:
            admin_idx = i
            break
    core = segments[:admin_idx]
    if not core:
        return _ParsedAddress("", (), "")

    start = 0
    while start < len(core) and _is_unit_or_building(core[start]):
        start += 1
    end = len(core)
    while end > start and _is_unit_or_building(core[end - 1]):
        end -= 1
    core = core[start:end]
    if not core:
        return _ParsedAddress("", (), "")

    house = ""
    alleys: list[tuple[str, str]] = []
    street = ""

    for seg in core:
        rest = seg.strip()
        while rest:
            if not alleys and not house and _is_unit_or_building(rest):
                break
            if alley_match := _ALLEY_TOKEN_RE.match(rest):
                alleys.append((alley_match.group(1), alley_match.group(2)))
                rest = (alley_match.group(3) or "").strip()
                continue
            if not house and not alleys and (house_match := _HOUSE_TOKEN_RE.match(rest)):
                house = _norm_number(house_match.group(1))
                rest = (house_match.group(2) or "").strip()
                continue
            if not street:
                candidate = _strip_street(rest)
                if candidate and not candidate.isdigit():
                    street = candidate
            break

    return _ParsedAddress(house=house, alleys=_canonical_alleys(alleys), street=street)


def _strip_leading_place_name(address_text: str, name_text: str) -> str:
    addr = _nfc(address_text)
    name = _nfc(name_text)
    if not addr or not name or "," not in addr:
        return addr
    first, rest = addr.split(",", 1)
    if _fold(first) == _fold(name):
        return rest.strip()
    return addr


def _parse_place(place: Mapping[str, Any]) -> _ParsedAddress:
    raw_name = place.get("name")
    name = raw_name if isinstance(raw_name, str) else ""
    raw_addr = place.get("address")
    addr_str = raw_addr if isinstance(raw_addr, str) else ""
    cleaned_addr = _strip_leading_place_name(addr_str, name)
    parsed = _parse_address(cleaned_addr)

    house = parsed.house
    alleys = parsed.alleys
    street = parsed.street

    if not house and isinstance(place.get("house_number"), str) and place["house_number"].strip():
        house = _norm_number(place["house_number"])
    if not street:
        for key in ("street", "road"):
            val = place.get(key)
            if isinstance(val, str) and val.strip():
                street = _strip_street(val)
                break
    if not street and not house and name:
        fallback = _parse_address(name)
        house = fallback.house
        alleys = alleys or fallback.alleys
        street = fallback.street

    return _ParsedAddress(house=house, alleys=alleys, street=street)


def validate_address(address: str, place: Mapping[str, Any], inside_ward: bool) -> dict[str, Any]:
    """Compare an input address with a WeMap candidate for manual review (`verified` is always False)."""
    if not isinstance(address, str) or not isinstance(place, Mapping) or not isinstance(inside_ward, bool):
        raise ValueError("Invalid arguments for validate_address")

    src = _parse_address(address)
    cand = _parse_place(place)
    reasons: list[str] = []

    if not inside_ward:
        reasons.append("outside_ward")

    if not src.street:
        street_status = "missing_in_address"
        reasons.append("missing_street_in_address")
    elif not cand.street:
        street_status = "missing_in_place"
        reasons.append("missing_street_in_place")
    elif src.street == cand.street:
        street_status = "exact"
    else:
        street_status = "mismatch"
        reasons.append("street_mismatch")

    if not src.house:
        house_status = "missing_in_address"
        reasons.append("missing_house_in_address")
    elif not cand.house:
        house_status = "missing_in_place"
        reasons.append("missing_house_in_place")
    elif src.house == cand.house:
        house_status = "exact"
    else:
        house_status = "mismatch"
        reasons.append("house_number_mismatch")

    if not src.alleys and not cand.alleys:
        alley_status = "not_applicable"
    elif src.alleys == cand.alleys:
        alley_status = "exact"
    elif src.alleys and not cand.alleys:
        alley_status = "missing_in_place"
        reasons.append("missing_alley_in_place")
    else:
        alley_status = "mismatch"
        reasons.append("alley_mismatch")

    score = 0
    if inside_ward:
        score += 30
    if street_status == "exact":
        score += 30
    elif street_status == "missing_in_place":
        score += 10
    if house_status == "exact":
        score += 30
    elif house_status == "missing_in_place":
        score += 10
    if alley_status in ("exact", "not_applicable"):
        score += 10
    elif alley_status == "missing_in_place":
        score += 5
    score = min(100, max(0, score))

    has_hard_mismatch = (
        not inside_ward
        or street_status == "mismatch"
        or house_status == "mismatch"
        or alley_status == "mismatch"
        or not _nfc(address)
        or (not cand.street and not cand.house and not cand.alleys)
    )
    if has_hard_mismatch:
        review_status = "reject_candidate"
    elif (
        inside_ward
        and street_status == "exact"
        and house_status == "exact"
        and alley_status in ("exact", "not_applicable")
    ):
        review_status = "priority_review"
        reasons.append("exact_address_inside_ward")
    else:
        review_status = "manual_review"

    return {
        "verified": False,
        "review_status": review_status,
        "inside_ward": inside_ward,
        "score": score,
        "matches": {
            "inside_ward": inside_ward,
            "house_number": house_status,
            "alley": alley_status,
            "street": street_status,
        },
        "parsed": {
            "address_house": src.house,
            "place_house": cand.house,
            "address_alleys": list(src.alleys),
            "place_alleys": list(cand.alleys),
            "address_street": src.street,
            "place_street": cand.street,
        },
        "reasons": list(dict.fromkeys(reasons)),
    }
