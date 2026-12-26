"""Extra keys are for anchored lookups only. Never split concatenated digits."""

import re

from app.services.address_parts import clean, fold
from pipelines.location_keys import Address, core, parse
from pipelines.location_nearby import explicit_key


def normalized(value: str) -> Address | None:
    raw = clean(value)
    if "/" in raw or re.search(r"\d\s*[-–&+]\s*\d", raw):
        return None
    raw = re.sub(r"^(?:p(?:hòng)?\.?\s*\d+\w*|tầng \d+)\s*[,;-]\s*", "", raw)
    raw = re.sub(r"^(?:số\s*:?\s*)?(\d+[a-z]?)\s*,\s*", "\\1 ", raw)
    raw = re.sub(r"\b(?:ngõ|ngách) số\s+", lambda m: m[0].split()[0] + " ", raw)
    raw = re.sub(
        r"\s*[,;]\s*(?:tổ dân phố|tổ \d+|tdp |phường |quận |xã |huyện |hà nội|tp\.|p\. |q\. ).*$", "", raw
    )
    raw = re.sub(r"^(ngõ \d+[a-z]?)\s*,\s*số (\d+[a-z]?)\s*,?\s+(.+)$", r"\2 \1 \3", raw)
    k = explicit_key(raw) or parse(raw)
    if (
        not k
        or len(k.street) < 4
        or len(k.house) > 4
        or re.search(r"\b(?:toa nha|khu do thi|du an|phong|tang|tdp|kdt|chung cu|lo dat)\b", k.street)
    ):
        return None
    return k


def named_route(address: str) -> tuple[str, str] | None:
    t = core(address)
    if t.count("ngo ") > 1 or "/" in t or "to dan pho " in t or "thanh pho " in t:
        return None
    lane = re.search(r"\bngo (\d{1,4}[a-z]?) (?:duong |pho )?([a-z][a-z0-9 ]+)$", t)
    if lane:
        return lane[1], lane[2]
    k = normalized(address)
    if k:
        return k.alley, k.street
    street = re.search(r"\b(?:duong|pho) ([a-z][a-z0-9 ]{3,})$", t)
    if street and not re.search(r"\b(?:ngach|hem|ngo|quoc lo|km)\b", fold(t)):
        return "", street[1]
    return None
