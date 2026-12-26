"""Conservative Hanoi address keys. Slashes require a separate, corroborated interpretation."""

import re
from typing import NamedTuple

from app.services.address_parts import fold, suffix


class Address(NamedTuple):
    house: str
    sub: str
    alley: str
    street: str


def admin(address: str) -> tuple[str, str]:
    ward, district = suffix(address)
    if not re.match(r"^(?:phuong|xa|thi tran) ", ward):
        return "", district
    return ward, district


def name_key(name: str) -> str:
    name = re.sub("[^a-z0-9]+", " ", fold(name)).strip()
    return re.sub(
        r"^(?:(?:tong cong ty|cong ty|cty|tnhh|co phan|mot thanh vien|1tv|mtv|cp|"
        r"trach nhiem huu han|ctcp|tap doan|dntn|doanh nghiep tu nhan) +)+",
        "",
        name,
    )


def core(address: str) -> str:
    s = fold(address).replace("–", "-")
    s = re.sub(r"\bng\.\s*(?=\d)", "ngo ", s)
    s = re.split(
        r"[,;]\s*(?:(?:phuong|quan|huyen|thi xa|xa|thi tran|ha noi|thanh pho|viet nam|to dan pho|to \d+)\b|q\.|tp\.|p\.\s*[^,]+,\s*q\.)| +- +(?:phuong|quan|huyen|thi xa|xa|thi tran|ha noi|thanh pho)\b",
        s,
    )[0]
    chunks = [u.strip() for u in re.split("[,;]", s) if u.strip()]
    while len(chunks) > 1 and re.match(
        r"^(?:tang|lau|van phong|phong|toa nha|toa|can ho|ki ot|kiot|gian hang|cua hang|chung cu|nha [a-z]|shop)\b",
        chunks[0],
    ):
        chunks.pop(0)
    return re.sub(r"^(?:so nha|nha so|so|sn)\s*:?\s+", "", " ".join(chunks))


def parse(address: str) -> Address | None:
    text = core(address)
    m = re.fullmatch(
        r"(\d{1,4}[a-z]?) (?:ngach (\d{1,4}[a-z]?) )?(?:ngo (\d{1,4}[a-z]?) )?(?:(?:duong|pho|d\.|p\.) )?([a-z0-9 ]+)",
        text,
    )
    if not m:
        return None
    h, sub, al, st = m.groups()
    if (
        (sub and not al)
        or len(st) < 3
        or re.match(
            r"^(?:ngo \d|ngach |to (?!hieu|ngoc van|huu)|thon |xom |khu |cum |lang (?!ha|yen)|lien ke |duong so |lo (?!duc$|ren$|su$)|nha (?!chung$|tho$)|thua |chung cu |tt |tt\d|xa (?!dan$)|phuong (?!mai$|liet$)|quan (?!thanh$|su$|hoa$)|so |hem |tang |ngo$|kdt|kcn|du an |dich vu |tap the |\d)",
            st,
        )
        or re.search(r"\b(?:ngo \d|ngach |hem |tang \d)| (?:phuong |quan |huyen )", st)
    ):
        return None
    if not h.lstrip("0") or h.startswith("0") and not h.lstrip("0")[0].isdigit():
        return None
    return Address(h.lstrip("0"), sub or "", al or "", st)
