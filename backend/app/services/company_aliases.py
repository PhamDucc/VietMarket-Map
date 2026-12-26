"""Offline Vietnamese company and bank name comparison.

`brand_match` is strictly a secondary corroborating signal to be consulted
only after address matching has succeeded. A `True` result never sets
`verified=True` or proves that a map point represents the registered entity.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_DOTTED = re.compile(r"(?<![a-z0-9])[a-z](?:\.[a-z])+\.?(?![a-z0-9])")
_DASH_SPLIT = re.compile(r"\s*[-–—]+\s*")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_BRANCH_NUMBER = re.compile(r"^so\s+0*(\d+)$")

_BRANCH_MARKERS: tuple[tuple[str, str], ...] = (
    ("van phong dai dien", "vpdd"),
    ("dia diem kinh doanh", "ddkd"),
    ("phong giao dich", "pgd"),
    ("chi nhanh", "cn"),
    ("tru so chinh", "hq"),
    ("hoi so chinh", "hq"),
    ("tru so", "hq"),
    ("hoi so", "hq"),
    ("rep office", "vpdd"),
    ("branch", "cn"),
    ("vpdd", "vpdd"),
    ("ddkd", "ddkd"),
    ("pgd", "pgd"),
    ("atm", "atm"),
    ("cdm", "atm"),
    ("crm", "atm"),
    ("cn", "cn"),
)

_BRANCH_MARKER_RE = re.compile(
    r"(?<![a-z0-9])(" + "|".join(re.escape(phrase) for phrase, _ in _BRANCH_MARKERS) + r")(?![a-z0-9])"
)
_MARKER_KIND = dict(_BRANCH_MARKERS)

_PHRASE_NORMALIZATIONS: tuple[tuple[str, str], ...] = (
    ("thuong mai co phan", "tmcp"),
    ("trach nhiem huu han", "tnhh"),
    ("mot thanh vien", "mtv"),
)

_COMPANY_PREFIXES: tuple[str, ...] = (
    "cong ty tnhh hai thanh vien tro len",
    "cong ty tnhh 2 thanh vien tro len",
    "cong ty tnhh 1 thanh vien",
    "cong ty tnhh mtv",
    "cong ty tnhh 1tv",
    "cong ty tnhh 2tv",
    "cong ty tnhh",
    "cty tnhh mtv",
    "cty tnhh 1tv",
    "cty tnhh 2tv",
    "cty tnhh",
    "cong ty co phan",
    "cong ty cp",
    "cty co phan",
    "cty cp",
    "ctcp",
    "tnhh mtv",
    "tnhh 1tv",
    "tnhh 2tv",
    "tnhh",
    "cong ty hop danh",
    "cty hop danh",
    "cong ty lien doanh",
    "doanh nghiep tu nhan",
    "dntn",
    "cong ty tu nhan",
    "cong ty",
    "cty",
    "hop tac xa",
    "htx",
    "ho kinh doanh ca the",
    "ho kinh doanh",
    "hkd",
)

_BANK_PREFIXES: tuple[str, ...] = (
    "ngan hang thuong mai tnhh mtv",
    "ngan hang thuong mai tnhh",
    "ngan hang tmcp",
    "ngan hang tnhh mtv",
    "ngan hang tnhh",
    "ngan hang",
    "nh tmcp",
    "nh tnhh mtv",
    "nh tnhh",
    "nh",
)

_LEGAL_SUFFIXES: tuple[str, ...] = (
    "joint stock commercial bank",
    "joint stock company",
    "company limited",
    "corporation",
    "incorporated",
    "co ltd",
    "tnhh mtv",
    "tnhh",
    "mtv",
    "ctcp",
    "limited",
    "jsc",
    "ltd",
    "corp",
    "inc",
    "llc",
    "cp",
)

_NON_BANK_ENTITY_PREFIXES: tuple[str, ...] = (
    "cong ty",
    "cty",
    "ctcp",
    "tnhh",
    "doanh nghiep",
    "dntn",
    "hop tac xa",
    "htx",
    "ho kinh doanh",
    "hkd",
)

_BANK_ALIASES: dict[str, str] = {
    alias: canonical
    for canonical, aliases in (
        (
            "mb",
            (
                "ngan hang tmcp quan doi",
                "ngan hang quan doi",
                "military commercial joint stock bank",
                "military bank",
                "mbbank",
                "mb bank",
                "mb",
            ),
        ),
        (
            "vpbank",
            (
                "ngan hang tmcp viet nam thinh vuong",
                "ngan hang viet nam thinh vuong",
                "vietnam prosperity joint stock commercial bank",
                "vpbank",
                "vp bank",
                "vpb",
            ),
        ),
        (
            "bidv",
            (
                "ngan hang tmcp dau tu va phat trien viet nam",
                "ngan hang dau tu va phat trien viet nam",
                "bank for investment and development of vietnam",
                "bidv",
            ),
        ),
        (
            "vietcombank",
            (
                "ngan hang tmcp ngoai thuong viet nam",
                "ngan hang ngoai thuong viet nam",
                "joint stock commercial bank for foreign trade of vietnam",
                "vietcombank",
                "vietcom bank",
                "vcb",
            ),
        ),
        (
            "vietinbank",
            (
                "ngan hang tmcp cong thuong viet nam",
                "ngan hang cong thuong viet nam",
                "vietnam joint stock commercial bank for industry and trade",
                "vietinbank",
                "vietin bank",
                "ctg",
            ),
        ),
        (
            "agribank",
            (
                "ngan hang nong nghiep va phat trien nong thon viet nam",
                "ngan hang nong nghiep va phat trien nong thon",
                "ngan hang nong nghiep",
                "vietnam bank for agriculture and rural development",
                "agribank",
                "agri bank",
            ),
        ),
        (
            "techcombank",
            (
                "ngan hang tmcp ky thuong viet nam",
                "ngan hang ky thuong viet nam",
                "vietnam technological and commercial joint stock bank",
                "techcombank",
                "techcom bank",
                "tcb",
            ),
        ),
        (
            "acb",
            (
                "ngan hang tmcp a chau",
                "ngan hang a chau",
                "asia commercial joint stock bank",
                "acb bank",
                "acb",
            ),
        ),
        (
            "sacombank",
            (
                "ngan hang tmcp sai gon thuong tin",
                "ngan hang sai gon thuong tin",
                "sacombank",
                "sacom bank",
                "stb",
            ),
        ),
        (
            "tpbank",
            (
                "ngan hang tmcp tien phong",
                "ngan hang tien phong",
                "tien phong bank",
                "tpbank",
                "tp bank",
                "tpb",
            ),
        ),
        (
            "hdbank",
            (
                "ngan hang tmcp phat trien thanh pho ho chi minh",
                "ngan hang tmcp phat trien tp ho chi minh",
                "ngan hang tmcp phat trien tphcm",
                "hdbank",
                "hd bank",
                "hdb",
            ),
        ),
        (
            "vib",
            (
                "ngan hang tmcp quoc te viet nam",
                "ngan hang tmcp quoc te",
                "vietnam international bank",
                "vib bank",
                "vib",
            ),
        ),
        (
            "shb",
            (
                "ngan hang tmcp sai gon ha noi",
                "ngan hang sai gon ha noi",
                "saigon hanoi bank",
                "shb bank",
                "shb",
            ),
        ),
        (
            "ocb",
            (
                "ngan hang tmcp phuong dong",
                "ngan hang phuong dong",
                "orient commercial bank",
                "ocb bank",
                "ocb",
            ),
        ),
        (
            "msb",
            (
                "ngan hang tmcp hang hai viet nam",
                "ngan hang tmcp hang hai",
                "maritime bank",
                "msb bank",
                "msb",
            ),
        ),
        (
            "seabank",
            (
                "ngan hang tmcp dong nam a",
                "ngan hang dong nam a",
                "southeast asia commercial bank",
                "seabank",
                "sea bank",
                "ssb",
            ),
        ),
        (
            "lpbank",
            (
                "ngan hang tmcp loc phat viet nam",
                "ngan hang tmcp buu dien lien viet",
                "lienvietpostbank",
                "lien viet post bank",
                "lpbank",
                "lp bank",
                "lpb",
            ),
        ),
        (
            "eximbank",
            (
                "ngan hang tmcp xuat nhap khau viet nam",
                "ngan hang xuat nhap khau viet nam",
                "eximbank",
                "exim bank",
                "eib",
            ),
        ),
        (
            "abbank",
            (
                "ngan hang tmcp an binh",
                "ngan hang an binh",
                "an binh bank",
                "abbank",
                "ab bank",
                "abb",
            ),
        ),
        (
            "namabank",
            (
                "ngan hang tmcp nam a",
                "ngan hang nam a",
                "nam a bank",
                "namabank",
                "nab",
            ),
        ),
        (
            "bacabank",
            (
                "ngan hang tmcp bac a",
                "ngan hang bac a",
                "bac a bank",
                "bacabank",
                "bab",
            ),
        ),
        (
            "pvcombank",
            (
                "ngan hang tmcp dai chung viet nam",
                "ngan hang dai chung viet nam",
                "pvcombank",
                "pvcom bank",
            ),
        ),
        (
            "ncb",
            (
                "ngan hang tmcp quoc dan",
                "ngan hang quoc dan",
                "national citizen bank",
                "ncb bank",
                "ncb",
            ),
        ),
        (
            "baovietbank",
            (
                "ngan hang tmcp bao viet",
                "ngan hang bao viet",
                "baoviet bank",
                "baovietbank",
                "bvb",
            ),
        ),
        (
            "vietabank",
            (
                "ngan hang tmcp viet a",
                "ngan hang viet a",
                "viet a bank",
                "vietabank",
                "vab",
            ),
        ),
        (
            "vietbank",
            (
                "ngan hang tmcp viet nam thuong tin",
                "vietnam thuong tin",
                "vietbank",
                "viet bank",
                "vbb",
            ),
        ),
        (
            "kienlongbank",
            (
                "ngan hang tmcp kien long",
                "ngan hang kien long",
                "kienlongbank",
                "kien long bank",
                "klb",
            ),
        ),
        (
            "pgbank",
            (
                "ngan hang tmcp thinh vuong va phat trien",
                "ngan hang tmcp xang dau petrolimex",
                "pgbank",
                "pg bank",
                "pgb",
            ),
        ),
        (
            "saigonbank",
            (
                "ngan hang tmcp sai gon cong thuong",
                "saigonbank",
                "saigon bank",
                "sgb",
            ),
        ),
        (
            "scb",
            (
                "ngan hang tmcp sai gon",
                "sai gon commercial bank",
                "scb bank",
                "scb",
            ),
        ),
        (
            "shinhan",
            (
                "ngan hang tnhh mtv shinhan viet nam",
                "ngan hang shinhan viet nam",
                "shinhan bank vietnam",
                "shinhan bank",
                "shinhan",
            ),
        ),
        (
            "woori",
            (
                "ngan hang tnhh mtv woori viet nam",
                "ngan hang woori viet nam",
                "woori bank vietnam",
                "woori bank",
                "woori",
            ),
        ),
        (
            "hsbc",
            (
                "ngan hang tnhh mtv hsbc viet nam",
                "ngan hang hsbc viet nam",
                "hsbc vietnam",
                "hsbc bank",
                "hsbc",
            ),
        ),
        (
            "uob",
            (
                "ngan hang tnhh mtv uob viet nam",
                "ngan hang uob viet nam",
                "uob vietnam",
                "uob bank",
                "uob",
            ),
        ),
        (
            "standard_chartered",
            (
                "ngan hang tnhh mtv standard chartered viet nam",
                "standard chartered vietnam",
                "standard chartered bank",
                "standard chartered",
            ),
        ),
        (
            "public_bank",
            (
                "ngan hang tnhh mtv public viet nam",
                "public bank vietnam",
                "public bank",
            ),
        ),
        (
            "hong_leong",
            (
                "ngan hang tnhh mtv hong leong viet nam",
                "hong leong bank vietnam",
                "hong leong bank",
            ),
        ),
        (
            "citibank",
            (
                "citibank vietnam",
                "citibank",
                "citi bank",
            ),
        ),
    )
    for alias in aliases
}
_SORTED_BANK_ALIASES = tuple(sorted(_BANK_ALIASES, key=len, reverse=True))

_GENERIC_TOKENS = frozenset(
    {
        "agency",
        "and",
        "atm",
        "banh",
        "bank",
        "bat",
        "bds",
        "benh",
        "building",
        "ca",
        "cafe",
        "cdm",
        "center",
        "centre",
        "chi",
        "chinh",
        "cn",
        "co",
        "coffee",
        "cong",
        "corp",
        "crm",
        "ctcp",
        "cty",
        "cua",
        "dau",
        "ddkd",
        "dich",
        "doanh",
        "dong",
        "dt",
        "du",
        "dv",
        "fitness",
        "gia",
        "giai",
        "giao",
        "global",
        "group",
        "gym",
        "ha",
        "hair",
        "hang",
        "hkd",
        "hoa",
        "hoi",
        "holding",
        "holdings",
        "homestay",
        "hop",
        "hotel",
        "htx",
        "huyen",
        "inc",
        "jsc",
        "khach",
        "kham",
        "kinh",
        "lich",
        "llc",
        "local",
        "ltd",
        "mai",
        "mart",
        "media",
        "mini",
        "minishop",
        "moi",
        "mtv",
        "nail",
        "nam",
        "new",
        "ngan",
        "nghe",
        "nghi",
        "nghiep",
        "nh",
        "nha",
        "noi",
        "office",
        "pgd",
        "phap",
        "phat",
        "phe",
        "pho",
        "phong",
        "phuong",
        "pt",
        "quan",
        "quay",
        "quoc",
        "salon",
        "san",
        "service",
        "services",
        "shop",
        "sieu",
        "so",
        "spa",
        "store",
        "studio",
        "sua",
        "sx",
        "tai",
        "tap",
        "te",
        "tea",
        "tech",
        "technology",
        "thanh",
        "thi",
        "thuoc",
        "thuong",
        "tiem",
        "tm",
        "tmcp",
        "tmdv",
        "tnhh",
        "toa",
        "tong",
        "tower",
        "tp",
        "tra",
        "trading",
        "trien",
        "tru",
        "trung",
        "tu",
        "va",
        "van",
        "viet",
        "vietnam",
        "vp",
        "vpdd",
        "vu",
        "xa",
        "xay",
        "xd",
        "xuat",
        "y",
    }
)

_MIN_CORE_ALNUM = 4


@dataclass(frozen=True)
class _ParsedName:
    core: str
    bank: str | None
    bank_tail: str
    is_non_bank_entity: bool
    branch_kind: str | None
    branch_id: str | None


def _fold_segment(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold().replace("đ", "d")
    text = "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch))
    text = _DOTTED.sub(lambda match: match.group(0).replace(".", ""), text)
    text = " ".join(_NON_ALNUM.sub(" ", text).split())
    for source, target in _PHRASE_NORMALIZATIONS:
        text = re.sub(rf"(?<![a-z0-9]){re.escape(source)}(?![a-z0-9])", target, text)
    return " ".join(text.split())


def _starts_with_phrase(text: str, phrase: str) -> bool:
    return text == phrase or text.startswith(phrase + " ")


def _ends_with_phrase(text: str, phrase: str) -> bool:
    return text == phrase or text.endswith(" " + phrase)


def _normalize_branch_id(raw: str) -> str:
    text = _fold_segment(raw)
    if text.startswith("tai "):
        text = text[4:].strip()
    if text == "sgd":
        return "so giao dich"
    if match := _BRANCH_NUMBER.match(text):
        return str(int(match.group(1)))
    return text


def _split_branch(value: str) -> tuple[str, str | None, str | None]:
    raw = unicodedata.normalize("NFKC", value)
    segments = [part.strip() for part in _DASH_SPLIT.split(raw) if part.strip()]
    if len(segments) >= 2:
        for index, segment in enumerate(segments):
            folded = _fold_segment(segment)
            match = _BRANCH_MARKER_RE.match(folded)
            if not match:
                continue
            kind = _MARKER_KIND[match.group(1)]
            remainder = folded[match.end() :].strip()
            other = " ".join(_fold_segment(part) for i, part in enumerate(segments) if i != index).strip()
            if other and (
                not remainder
                or not any(_starts_with_phrase(remainder, p) for p in (*_COMPANY_PREFIXES, *_BANK_PREFIXES))
            ):
                return other, kind, _normalize_branch_id(remainder)
            if remainder and " tai " in remainder:
                company, branch = remainder.rsplit(" tai ", 1)
                return company.strip(), kind, _normalize_branch_id(branch)
        folded_all = " ".join(_fold_segment(part) for part in segments).strip()
    else:
        folded_all = _fold_segment(raw)

    match = _BRANCH_MARKER_RE.search(folded_all)
    if not match:
        return folded_all, None, None
    kind = _MARKER_KIND[match.group(1)]
    before = folded_all[: match.start()].strip()
    after = folded_all[match.end() :].strip()
    if before:
        return before, kind, _normalize_branch_id(after)
    if " tai " in after:
        company, branch = after.rsplit(" tai ", 1)
        return company.strip(), kind, _normalize_branch_id(branch)
    return after, kind, ""


def _strip_legal(text: str) -> str:
    current = text
    while True:
        changed = False
        for prefix in (*_COMPANY_PREFIXES, *_BANK_PREFIXES):
            if _starts_with_phrase(current, prefix):
                rest = current[len(prefix) :].strip()
                if rest:
                    current = rest
                    changed = True
                    break
        if not changed:
            break
    while True:
        changed = False
        for suffix in _LEGAL_SUFFIXES:
            if _ends_with_phrase(current, suffix):
                rest = current[: -len(suffix)].strip()
                if rest:
                    current = rest
                    changed = True
                    break
        if not changed:
            break
    return current


def _match_bank(text: str, *, allow: bool) -> tuple[str | None, str]:
    if not allow or not text:
        return None, ""
    for alias in _SORTED_BANK_ALIASES:
        if _starts_with_phrase(text, alias):
            return _BANK_ALIASES[alias], text[len(alias) :].strip()
    return None, ""


def _parse_name(value: str) -> _ParsedName | None:
    company_raw, branch_kind, branch_id = _split_branch(value)
    if not company_raw:
        return None
    is_non_bank_entity = any(_starts_with_phrase(company_raw, p) for p in _NON_BANK_ENTITY_PREFIXES)
    bank, bank_tail = _match_bank(company_raw, allow=not is_non_bank_entity)
    core = _strip_legal(company_raw)
    return _ParsedName(
        core=core,
        bank=bank,
        bank_tail=bank_tail,
        is_non_bank_entity=is_non_bank_entity,
        branch_kind=branch_kind,
        branch_id=branch_id,
    )


def _is_distinctive(core: str) -> bool:
    if not core:
        return False
    compact = core.replace(" ", "")
    if len(compact) < _MIN_CORE_ALNUM or not any(ch.isalpha() for ch in compact):
        return False
    return not all(token in _GENERIC_TOKENS for token in core.split())


def _bank_match(first: _ParsedName, second: _ParsedName) -> bool:
    if not first.bank or first.bank != second.bank:
        return False
    if first.branch_kind is not None and second.branch_kind is not None:
        return (
            not first.bank_tail
            and not second.bank_tail
            and first.branch_kind == second.branch_kind
            and first.branch_id == second.branch_id
        )
    if first.branch_kind is None and second.branch_kind is None:
        return not first.bank_tail and not second.bank_tail
    with_branch, plain = (first, second) if first.branch_kind is not None else (second, first)
    return (
        not with_branch.bank_tail
        and bool(with_branch.branch_id)
        and bool(plain.bank_tail)
        and _normalize_branch_id(plain.bank_tail) == with_branch.branch_id
    )


def _core_match(first: _ParsedName, second: _ParsedName) -> bool:
    if first.branch_kind is not None and second.branch_kind is not None:
        return (
            _is_distinctive(first.core)
            and first.core == second.core
            and first.branch_kind == second.branch_kind
            and first.branch_id == second.branch_id
        )
    if first.branch_kind is None and second.branch_kind is None:
        return _is_distinctive(first.core) and first.core == second.core
    with_branch, plain = (first, second) if first.branch_kind is not None else (second, first)
    if not _is_distinctive(with_branch.core) or not with_branch.branch_id:
        return False
    if not _starts_with_phrase(plain.core, with_branch.core):
        return False
    tail = plain.core[len(with_branch.core) :].strip()
    return bool(tail) and _normalize_branch_id(tail) == with_branch.branch_id


def brand_match(registered: str, place: str) -> bool:
    """Return True if two normalized VN legal/place names likely share a brand.

    This is only a secondary hint after address matching; callers must never
    treat a True return value as independent verification of a location.
    """
    if not isinstance(registered, str) or not isinstance(place, str):
        return False
    first = _parse_name(registered)
    second = _parse_name(place)
    if not first or not second:
        return False
    if first.bank or second.bank:
        return _bank_match(first, second)
    return _core_match(first, second)
