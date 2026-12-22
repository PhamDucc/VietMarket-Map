"""Normalize administrative suffixes, preserving house numbers in original records."""

import re
import unicodedata
from collections import defaultdict


def clean(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().strip(" .").split())


def fold(text: str) -> str:
    nfd = unicodedata.normalize("NFD", clean(text).replace("đ", "d"))
    return "".join(c for c in nfd if not unicodedata.combining(c))


PREFIXES = {
    "tx": "thi xa",
    "tt": "thi tran",
    "x": "xa",
    "p": "phuong",
    "h": "huyen",
    "q": "quan",
    "tp": "thanh pho",
}


def expand(text: str) -> str:
    return re.sub(r"^(tx|tt|tp|x|p|h|q)(?:\.\s*|\s+)", lambda m: PREFIXES[m[1]] + " ", fold(text))


def suffix(address: str) -> tuple[str, str]:
    parts = [expand(p) for p in re.split(r"[,;]", address) if p.strip()]
    if parts and parts[-1] in ("viet nam", "vn"):
        parts.pop()
    if parts and parts[-1] in ("ha noi", "thanh pho ha noi", "thanh pho hn", "hn"):
        parts.pop()
    if len(parts) >= 2 and parts[-1].startswith(("huyen ", "quan ", "thi xa ")):
        return parts[-2], parts[-1]
    return (parts[-1] if parts else ""), ""


def unique_names(names: dict[str, str]) -> dict[str, str]:
    lookup: dict[str, set[str]] = defaultdict(set)
    for name, code in names.items():
        lookup[fold(name)].add(code)
    return {key: next(iter(codes)) for key, codes in lookup.items() if len(codes) == 1}
