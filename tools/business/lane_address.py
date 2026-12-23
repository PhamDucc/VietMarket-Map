"""Parse a single explicitly numbered Hanoi alley address, preserving every level."""

import re

from alley_points import canonical
from company_map import before_ward, unsafe_address
from vn_address import street_key

NUM = r"[1-9]\d{0,3}[a-z]?"
TAIL = r"(?P<street>[^\W\d_][\w .'-]*)"
PREFIX = rf"(?:(?:số(?: nhà)?|nhà(?: số)?|sn)\s*)?0?(?P<no>{NUM}) "
EXPLICIT = re.compile(
    PREFIX
    + rf"(?:hẻm (?P<small>{NUM}) )?ngách (?P<sub>{NUM}) ngõ (?P<lane>{NUM}) "
    + TAIL
)
COMPACT = re.compile(
    PREFIX + rf"(?P<kind>ngõ|ngách|hẻm) (?P<path>{NUM}(?:/{NUM}){{0,2}}) " + TAIL
)


def lane_key(address):
    civic = before_ward(address)
    if unsafe_address(civic) or re.search(
        r"\b(?:cạnh|sau|đối diện|và|hoặc|lô|xóm|cụm|km|thôn|khu|tầng|phòng)\b", civic
    ):
        return None
    civic = re.sub(r",\s*(?:tổ(?: dân phố)?|tdp)\s*(?:số\s*)?\d+[a-z]?$", "", civic)
    civic = re.sub(r"\bnghách\b", "ngách", civic)
    civic = re.sub(r"\b(ngõ|ngách|hẻm)\s*(?:số\s*)?(?=\d)", r"\1 ", civic)
    civic = re.sub(r"\s*/\s*", "/", civic)
    civic = " ".join(civic.replace(",", " ").split())
    civic = re.sub(r"\b(ngõ|ngách|hẻm) 0+(?=[1-9])", r"\1 ", civic)
    civic = re.sub(r"(?<=/)0+(?=[1-9])", "", civic)
    civic = re.sub(rf" ngách ({NUM})/({NUM}) ngõ \1 ", r" ngách \2 ngõ \1 ", civic)
    civic = re.sub(rf" ngõ ({NUM}) ngách ({NUM}) ", r" ngách \2 ngõ \1 ", civic)
    match = EXPLICIT.fullmatch(civic)
    if match:
        path = f"{match['lane']}/{match['sub']}"
        kind = "ngách"
        if match["small"]:
            path += "/" + match["small"]
            kind = "hẻm"
    else:
        match = COMPACT.fullmatch(civic)
        if not match:
            return None
        path = match["path"]
        kind = {0: "ngõ", 1: "ngách", 2: "hẻm"}[path.count("/")]
        if match["kind"] not in ("ngõ", kind):
            return None
    street = street_key(match["street"])
    if len(street) < 2 or re.search(
        r"\d|\b(?:số|ngõ|hẻm|kiệt|ngách|tdp|tổ|nghách|lầu|gian|thửa|phố|đường)\b",
        street,
    ):
        return None
    return match["no"], canonical(f"{kind} {path} {street}")


def compressed(address):
    """Lost separator in a legacy registry. A lookup hint only, never a house pin."""
    text = before_ward(address)
    hit = re.fullmatch(
        r"(?:(?:số(?: nhà)?|nhà(?: số)?)\s*)?\d+[a-z]?,? (ngách|hẻm) (\d{2,10}),? ([^,;/]+)(?:, tổ \d+)?",
        text,
    )
    if hit and not unsafe_address(text):
        return (hit[1], hit[2], street_key(hit[3]))
    return None
