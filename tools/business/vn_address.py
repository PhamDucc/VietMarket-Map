"""Parser địa chỉ doanh nghiệp Hà Nội thuần Python 3.12 stdlib (offline) để ghép với OSM.

Chỉ trích xuất cặp (số nhà, street_key) khi địa chỉ rõ nghĩa; tuyệt đối không lấy
số tầng/phòng/tòa nhà/ngõ làm số nhà, không tự rút gọn số ghép '/' và không đánh đồng
nhiều địa chỉ hoặc khoảng số.
"""

import re
import unicodedata

_VN_UPPER = "A-ZÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
_VN_LOWER = "a-zàáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"

_OA_TONE = {"à": "òa", "á": "óa", "ả": "ỏa", "ã": "õa", "ạ": "ọa"}
_OE_TONE = {"è": "òe", "é": "óe", "ẻ": "ỏe", "ẽ": "õe", "ẹ": "ọe"}
_UY_TONE = {"ỳ": "ùy", "ý": "úy", "ỷ": "ủy", "ỹ": "ũy", "ỵ": "ụy"}

_OA_RE = re.compile(r"o([àáảãạ])(?![^\W\d_])")
_OE_RE = re.compile(r"o([èéẻẽẹ])(?![^\W\d_])")
_UY_RE = re.compile(r"(?<!q)u([ỳýỷỹỵ])(?![^\W\d_])")

_SLASH_TAIL = r"(?:/\d{1,5}[a-z]?){0,3}"
_ALLEY_ID = r"\d{1,4}[a-z]?(?:/\d{1,4}[a-z]?){0,2}"
_HOUSE_NUM_PAT = rf"\d{{1,5}}[a-z]?{_SLASH_TAIL}"

_HOUSE_NUM_RE = re.compile(rf"^{_HOUSE_NUM_PAT}$")
_ALLEY_ID_RE = re.compile(rf"^{_ALLEY_ID}$")

_SLASH_SPACE_RE = re.compile(r"\s*/\s*")
_KW_DIGIT_RE = re.compile(r"(?i)\b(số(?:\s+nhà)?|tầng|lầu|phòng|căn|ngõ|ngách|hẻm)(?=\d)")
_DOT_PREFIX_RE = re.compile(r"(?i)\b(đ|p|q|tp)\.(?=\w)")
_NUM_KEYWORD_RE = re.compile(rf"(?i)(\b{_HOUSE_NUM_PAT})(?=(?:phố|đường|ngõ|ngách|hẻm)\b|đ\.\s)")
_NUM_SUFFIX_CAP_RE = re.compile(rf"(\b\d{{1,5}}{_SLASH_TAIL})([A-Z])(?=[{_VN_UPPER}][{_VN_LOWER}])")
_NUM_CAP_RE = re.compile(rf"(\b{_HOUSE_NUM_PAT})(?=[{_VN_UPPER}][{_VN_LOWER}])")

_STREET_PREFIX_RE = re.compile(r"^(?:đường\s+phố|đường|phố|đ\.)\s+")
_LEADING_ALLEY_RE = re.compile(rf"^(hẻm|ngách|ngõ)\s+({_ALLEY_ID})(?:\s+(.*)|$)")

_AREA_RE = re.compile(
    r"^(?:phường|xã(?!\s+đàn\b)|thị\s+trấn|quận|huyện|thị\s+xã|thành\s+phố|"
    r"tp\.?\s|tp$|p\.(?!\s*\d)\s*|q\.\s*|hà\s+nội|việt\s+nam)\b"
)
_RURAL_OR_BLOCK_RE = re.compile(
    r"\b(?:thôn|xóm|đội\s+\d+|tổ\s+dân\s+phố|tổ\s+\d+|cụm\s+\d+|"
    r"dãy\s+[a-z0-9]+|khu\s+tập\s+thể|ktt|kiệt\s+\d+|ấp\s+\d+|km\s*\d+)\b"
)
_RELATIVE_RE = re.compile(
    r"^(?:đối\s+diện|cạnh|bên\s+cạnh|gần|sau|trước|ngã\s+tư|ngã\s+ba|góc|chân\s+cầu|khu\s+vực|dọc)\b"
)
_UNIT_PREFIX_RE = re.compile(
    r"^(?:tầng|lầu|phòng|số\s+phòng|số\s+tầng|số\s+căn|số\s+ki[\s-]?ốt|số\s+gian|"
    r"căn(?:\s+hộ)?|sảnh|ki[\s-]?ốt|gian(?:\s+hàng)?|khối|tháp|tòa(?:\s+nhà)?|cao\s+ốc|"
    r"văn\s+phòng|vp|p\.\s*\d+[a-z]?|lô\s+[a-z0-9]+|ô\s+số|trung\s+tâm\s+thương\s+mại|tttm|"
    r"tổ\s+hợp|chung\s+cư|block|mặt\s+bằng)\b"
)
_BUILDING_WORD_RE = re.compile(
    r"\b(?:tower|building|plaza|center|centre|complex|mall|landmark|residence|"
    r"residences|hotel|palace|office|trung\s+tâm\s+thương\s+mại|cao\s+ốc|"
    r"chung\s+cư|khách\s+sạn|tòa\s+nhà)\b"
)
_STREET_EXCLUDE_RE = re.compile(
    r"^(?:ngõ|ngách|hẻm|tầng|lầu|phòng|căn|nhà|tòa|lô|khu|thôn|xóm|tổ|"
    r"phường|quận|huyện|thị\s+trấn|thị\s+xã|xã(?!\s+đàn\b))\b"
)
_ALLEY_WORD_RE = re.compile(r"\b(?:ngõ|ngách|hẻm)\b")
_EXPLICIT_HOUSE_START_RE = re.compile(r"^số(?:\s+nhà)?\s+\d")
_INLINE_UNIT_NO_DASH_RE = re.compile(
    r"^((?:tầng|lầu|phòng|căn(?:\s+hộ)?|ki[\s-]?ốt|gian(?:\s+hàng)?|p\.\s*)\s*[a-z0-9-]+)"
    r"\s+(số(?:\s+nhà)?\s+\d.+)$"
)
_TRAILING_PAREN_RE = re.compile(r"^(.*?)\s*\(([^()]+)\)\s*$")
_RANGE_OR_MULTI_RE = re.compile(rf"^(?:số(?:\s+nhà)?\s+)?{_HOUSE_NUM_PAT}\s*(?:[-+&]\s*\d|và\s+\d)")
_DECIMAL_HOUSE_RE = re.compile(r"^(?:số(?:\s+nhà)?\s+)?\d+\.\d+")
_EXTRACT_HOUSE_RE = re.compile(rf"^(?:số(?:\s+nhà)?\s+)?({_HOUSE_NUM_PAT})(?:\s+(.*)|$)")
_DIGITS_PREFIX_RE = re.compile(r"^(\d+)")

_ALLEY_RANK: dict[str, int] = {"hẻm": 0, "ngách": 1, "ngõ": 2}


def _nfc_space(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text or "").split())


def _normalize_vn_tones(text: str) -> str:
    text = _OA_RE.sub(lambda m: _OA_TONE[m.group(1)], text)
    text = _OE_RE.sub(lambda m: _OE_TONE[m.group(1)], text)
    return _UY_RE.sub(lambda m: _UY_TONE[m.group(1)], text)


def _fix_missing_spaces(segment: str) -> str:
    s = _SLASH_SPACE_RE.sub("/", segment)
    s = _KW_DIGIT_RE.sub(r"\1 ", s)
    s = _DOT_PREFIX_RE.sub(r"\1. ", s)
    s = _NUM_KEYWORD_RE.sub(r"\1 ", s)
    s = _NUM_SUFFIX_CAP_RE.sub(r"\1\2 ", s)
    s = _NUM_CAP_RE.sub(r"\1 ", s)
    return " ".join(s.split())


def _normalize_segment(text: str) -> str:
    return _normalize_vn_tones(_fix_missing_spaces(_nfc_space(text)).lower())


def _strip_street_prefix(text: str) -> str:
    candidate = _STREET_PREFIX_RE.sub("", text, count=1).strip()
    if candidate and not candidate.isdigit():
        return candidate
    return text


def street_key(text: str) -> str:
    """Chuẩn hóa tên đường/ngõ/ngách: NFC, chữ thường giữ dấu, đồng nhất dấu hòa/hoà."""
    if not text:
        return ""
    s = _normalize_segment(text).replace(",", " ")
    s = _SLASH_SPACE_RE.sub("/", s).strip(" ,;:-")
    s = " ".join(s.split())
    if not s:
        return ""

    alley_clauses: list[str] = []
    rest = s
    while m := _LEADING_ALLEY_RE.match(rest):
        alley_clauses.append(f"{m.group(1)} {m.group(2)}")
        rest = (m.group(3) or "").strip()

    if alley_clauses:
        tail = _strip_street_prefix(rest) if rest else ""
        parts = [*alley_clauses, tail] if tail else alley_clauses
        return " ".join(" ".join(parts).split())
    return " ".join(_strip_street_prefix(s).split())


def _all_parts_nonzero(value: str) -> bool:
    for seg in value.split("/"):
        m = _DIGITS_PREFIX_RE.match(seg)
        if not m or int(m.group(1)) <= 0:
            return False
    return True


def _valid_house_number(num: str) -> bool:
    return bool(_HOUSE_NUM_RE.fullmatch(num)) and _all_parts_nonzero(num)


def _valid_alley_id(aid: str) -> bool:
    return bool(_ALLEY_ID_RE.fullmatch(aid)) and _all_parts_nonzero(aid)


def _is_valid_parent_street(street: str) -> bool:
    if len(street) < 3 or not street[0].isalpha() or _STREET_EXCLUDE_RE.match(street):
        return False
    if not all(ch.isalnum() or ch in " -." for ch in street):
        return False
    return not (_RURAL_OR_BLOCK_RE.search(street) or _RELATIVE_RE.match(street))


def _is_unit_or_building(seg_lower: str) -> bool:
    if _ALLEY_WORD_RE.search(seg_lower) or _EXPLICIT_HOUSE_START_RE.match(seg_lower):
        return False
    if _UNIT_PREFIX_RE.match(seg_lower):
        return True
    return bool(_BUILDING_WORD_RE.search(seg_lower) and not re.match(r"^(?:đường|phố|đ\.|\d)", seg_lower))


def _split_inline_unit(seg_lower: str) -> list[str]:
    base = seg_lower
    if m := _TRAILING_PAREN_RE.match(base):
        outside, inside = m.group(1).strip(), m.group(2).strip()
        if (
            outside
            and _is_unit_or_building(inside)
            and not _ALLEY_WORD_RE.search(inside)
            and not _RELATIVE_RE.match(inside)
        ):
            base = outside

    if " - " in base:
        left, right = (part.strip() for part in base.split(" - ", 1))
        if _is_unit_or_building(left) and re.match(r"^(?:số(?:\s+nhà)?\s*)?\d", right):
            return [left, right]

    if m := _INLINE_UNIT_NO_DASH_RE.match(base):
        return [m.group(1).strip(), m.group(2).strip()]

    return [base]


def address_keys(address: str) -> list[tuple[str, str]]:
    """Trả về danh sách cặp (số nhà, street_key) đã chuẩn hóa, hoặc [] nếu mơ hồ."""
    if not address or not address.strip() or ";" in address:
        return []

    raw_parts = [_normalize_segment(p) for p in address.split(",")]
    parts = [p for p in raw_parts if p]
    if not parts:
        return []

    area_idx = next((i for i, p in enumerate(parts) if _AREA_RE.match(p)), len(parts))
    parts = parts[:area_idx]
    if not parts:
        return []

    expanded: list[str] = []
    for p in parts:
        expanded.extend(_split_inline_unit(p))

    if any(_RURAL_OR_BLOCK_RE.search(p) or _RELATIVE_RE.match(p) for p in expanded):
        return []

    start = 0
    while start < len(expanded) and _is_unit_or_building(expanded[start]):
        start += 1
    end = len(expanded)
    while end > start and _is_unit_or_building(expanded[end - 1]):
        end -= 1
    core = expanded[start:end]
    if not core:
        return []

    first = core[0]
    if _RANGE_OR_MULTI_RE.match(first) or _DECIMAL_HOUSE_RE.match(first):
        return []

    house_match = _EXTRACT_HOUSE_RE.match(first)
    if not house_match:
        return []
    house_no = house_match.group(1).lower()
    if not _valid_house_number(house_no):
        return []

    rem0 = (house_match.group(2) or "").strip()
    remainder_parts = ([rem0] if rem0 else []) + core[1:]

    alleys: list[tuple[str, str]] = []
    seen_kinds: set[str] = set()
    last_rank = -1
    street = ""
    end_idx = len(remainder_parts)

    for idx, raw_part in enumerate(remainder_parts):
        part = raw_part.strip()
        if not part:
            continue
        if not alleys and _is_unit_or_building(part):
            continue

        while m := _LEADING_ALLEY_RE.match(part):
            kind, aid = m.group(1), m.group(2)
            rank = _ALLEY_RANK[kind]
            if not _valid_alley_id(aid) or kind in seen_kinds or rank <= last_rank:
                return []
            alleys.append((kind, aid))
            seen_kinds.add(kind)
            last_rank = rank
            part = (m.group(3) or "").strip()

        if not part:
            continue

        if re.match(r"^(?:số\b|\d)", part) or _ALLEY_WORD_RE.search(part):
            return []
        candidate_street = street_key(part)
        if not _is_valid_parent_street(candidate_street):
            return []
        street = candidate_street
        end_idx = idx + 1
        break

    if not street:
        return []

    for tail in remainder_parts[end_idx:]:
        t = tail.strip()
        if not t or _is_unit_or_building(t):
            continue
        if (
            re.match(r"^(?:số\b|\d)", t)
            or _ALLEY_WORD_RE.search(t)
            or _STREET_PREFIX_RE.match(t)
            or any(ch.isdigit() for ch in t)
        ):
            return []

    alley_map = dict(alleys)
    if "ngách" in alley_map and "ngõ" not in alley_map and "/" not in alley_map["ngách"]:
        return []
    if (
        "hẻm" in alley_map
        and "ngõ" not in alley_map
        and "ngách" not in alley_map
        and "/" not in alley_map["hẻm"]
    ):
        return []

    primary_street = " ".join([*(f"{kind} {aid}" for kind, aid in alleys), street])
    keys: list[tuple[str, str]] = [(house_no, primary_street)]

    if "ngách" in alley_map and "ngõ" in alley_map and "hẻm" not in alley_map:
        ngach_val = alley_map["ngách"]
        ngo_val = alley_map["ngõ"]
        if "/" not in ngach_val and "/" not in ngo_val:
            keys.append((house_no, f"ngách {ngo_val}/{ngach_val} {street}"))
        elif ngach_val.startswith(f"{ngo_val}/") and ngach_val.count("/") == 1:
            sub_only = ngach_val.split("/", 1)[1]
            keys = [
                (house_no, f"ngách {ngach_val} {street}"),
                (house_no, f"ngách {sub_only} ngõ {ngo_val} {street}"),
            ]

    return list(dict.fromkeys(keys))
