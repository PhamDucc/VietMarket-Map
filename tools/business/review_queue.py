"""Lập hàng đợi duyệt ngoại tuyến từ ung_vien.csv của tools/business/toa_do.py (Python 3.12 stdlib).

Chỉ đọc CSV cục bộ UTF-8-sig, chấm điểm sơ bộ giữa địa chỉ tra và từng ứng viên
để chọn ứng viên tốt nhất theo nhóm site_id, gắn cờ rủi ro và xuất CSV hàng đợi duyệt.
Tuyệt đối không tự duyệt (trang_thai_duyet luôn là 'chua_duyet'), không bịa tọa độ/điểm
và không ghi đè file nguồn.
"""

import argparse
import csv
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

REQUIRED_COLUMNS: frozenset[str] = frozenset(
    {"site_id", "ten", "dia_chi", "phan_loai", "ung_vien", "lon", "lat"}
)

PRE_EXCLUDED_STATUSES: frozenset[str] = frozenset(
    {
        "thieu_dia_chi",
        "bo_qua",
        "ho_so_thay_doi",
        "kiem_tra_trang_thai",
        "kiem_tra_tinh",
        "dia_chi_it_chi_tiet",
        "kiem_tra_chuoi",
        "ma_xa_khong_du_5_so",
    }
)

HANOI_BBOX: tuple[float, float, float, float] = (105.28, 20.56, 106.02, 21.39)
AMBIGUOUS_GAP = 15

OUTPUT_FIELDS: tuple[str, ...] = (
    "site_id",
    "ten",
    "ma_so",
    "trang_thai_duyet",
    "goi_y",
    "ly_do",
    "co_trung",
    "phan_loai_nguon",
    "dia_chi_goc",
    "dia_chi_tra",
    "dia_chi_phan_hoi",
    "so_ung_vien",
    "ung_vien_tot_nhat",
    "diem_ung_vien_tot_nhat",
    "ung_vien_thu_hai",
    "chenh_lech_ung_vien",
    "lon",
    "lat",
    "ma_xa_du_kien",
    "ma_xa_gis",
    "kiem_tra_ranh",
    "so_nha_tra",
    "so_nha_phan_hoi",
    "duong_tra",
    "duong_phan_hoi",
    "ngay_tra",
    "ghi_cong",
)

_LEADING_UNIT_RE = re.compile(r"^(?:tang|lau|phong|p\.?|kiot|gian|can|toa(?:\s+nha)?|khu|lo|block)\b")
_ADMIN_SEGMENT_RE = re.compile(
    r"^(?:ha noi|viet nam|phuong\b|xa\b|thi tran\b|quan\b|huyen\b|thi xa\b|tp\.?\b|thanh pho\b)"
)
_EXPLICIT_HOUSE_RE = re.compile(r"\bso\s+(\d+[a-z]?(?:[/-]\d+[a-z]?)*)\b")
_LEADING_HOUSE_RE = re.compile(r"^(\d+[a-z]?(?:[/-]\d+[a-z]?)*)\b")
_NON_HOUSE_PREFIX_RE = re.compile(r"^(?:ngo|ngach|hem|tang|lau|phong|to|cum|lo|km|quoc lo|tinh lo)\b")
_STRIP_STREET_PREFIX_RE = re.compile(r"^(?:duong pho|dai lo|duong|pho|d|p)\s+(?=[a-z0-9])")
_REMOVE_LEADING_ADDR_TOKENS_RE = re.compile(
    r"^(?:(?:so|ngo|ngach|hem)\s+\d+[a-z]?(?:[/-]\d+[a-z]?)*|\d+[a-z]?(?:[/-]\d+[a-z]?)*)\s*"
)
_PUNCT_RE = re.compile(r"[.,;:/()\-]+")
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_WARD_CODE_RE = re.compile(r"^\d{5}$")
_HOUSE_STEM_RE = re.compile(r"^(\d+)")

_FORMULA_START_CHARS = ("=", "+", "-", "@", "\t", "\r", "\n")
_LEADING_SPACE_FORMULA_CHARS = ("=", "+", "-", "@")

_GENERIC_TOKENS: frozenset[str] = frozenset(
    {
        "ha",
        "noi",
        "viet",
        "nam",
        "phuong",
        "xa",
        "quan",
        "huyen",
        "duong",
        "pho",
        "so",
        "thanh",
        "tp",
        "thi",
        "tran",
        "ngo",
        "ngach",
        "hem",
        "tang",
        "lau",
        "phong",
        "toa",
        "nha",
        "khu",
        "lo",
    }
)


@dataclass(frozen=True, slots=True)
class _EvaluatedCandidate:
    ung_vien: str
    lon: float
    lat: float
    ma_xa_gis: str
    kiem_tra_ranh: str
    so_nha: str
    duong: str
    nhan: str
    ghi_cong: str
    ngay_tra: str
    row_index: int
    score: int
    boundary_ok: bool
    boundary_flag: str | None
    house_status: str
    street_status: str


def normal(text: str | None) -> str:
    """Chuẩn hóa NFC và gom khoảng trắng."""
    return " ".join(unicodedata.normalize("NFC", text or "").split())


def flat(text: str | None) -> str:
    """Hạ chữ thường, chuyển đ->d, bỏ dấu và gom khoảng trắng."""
    return " ".join(
        "".join(
            ch
            for ch in unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
            if not unicodedata.combining(ch)
        ).split()
    )


def _unescape_formula_prefix(text: str) -> str:
    if len(text) >= 2 and text[0] == "'" and text[1] in _LEADING_SPACE_FORMULA_CHARS:
        return text[1:]
    return text


def safe_csv(value: object) -> str:
    """Chặn CSV formula injection mà không nhân đôi dấu nháy đơn đã thoát."""
    if value is None:
        return ""
    s = str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ").strip("\r\n")
    if not s:
        return ""
    if s[0] in _FORMULA_START_CHARS or s.lstrip().startswith(_LEADING_SPACE_FORMULA_CHARS):
        return "'" + s
    return s


def _normalize_house_token(raw: str) -> str:
    cleaned = flat(_unescape_formula_prefix(raw))
    cleaned = re.sub(r"^so\s+", "", cleaned).strip()
    if not cleaned:
        return ""
    parts = []
    for seg in re.split(r"([/-])", cleaned):
        if seg in ("/", "-"):
            parts.append(seg)
        else:
            m = re.fullmatch(r"0*(\d+)([a-z]?)", seg.strip())
            if not m:
                return cleaned
            parts.append(m.group(1) + m.group(2))
    return "".join(parts)


def _house_stem(token: str) -> str:
    m = _HOUSE_STEM_RE.match(token)
    return m.group(1) if m else ""


def extract_house_number(address: str) -> str:
    """Tách số nhà chuẩn hóa từ địa chỉ tiếng Việt (bỏ qua tầng/phòng/tòa nhà đầu)."""
    raw = _unescape_formula_prefix(address)
    if not raw.strip():
        return ""
    segments = [flat(part) for part in raw.split(",") if flat(part)]
    non_admin = [seg for seg in segments if not _ADMIN_SEGMENT_RE.match(seg)]
    if not non_admin:
        return ""

    idx = 0
    while idx < len(non_admin) - 1 and _LEADING_UNIT_RE.match(non_admin[idx]):
        idx += 1

    for seg in non_admin[idx:]:
        explicit = _EXPLICIT_HOUSE_RE.search(seg)
        if explicit:
            return _normalize_house_token(explicit.group(1))
        if _NON_HOUSE_PREFIX_RE.match(seg):
            continue
        leading = _LEADING_HOUSE_RE.match(seg)
        if leading:
            return _normalize_house_token(leading.group(1))
    return ""


def normalize_street(text: str) -> str:
    """Chuẩn hóa tên đường/phố để so khớp không dấu."""
    cleaned = flat(_unescape_formula_prefix(text))
    cleaned = " ".join(_PUNCT_RE.sub(" ", cleaned).split())
    if not cleaned:
        return ""
    while True:
        updated = _STRIP_STREET_PREFIX_RE.sub("", cleaned, count=1).strip()
        if updated == cleaned:
            break
        cleaned = updated
    return cleaned


def extract_street_name(address: str) -> str:
    """Tách tên đường/phố chính từ địa chỉ tiếng Việt."""
    raw = _unescape_formula_prefix(address)
    if not raw.strip():
        return ""
    segments = [flat(part) for part in raw.split(",") if flat(part)]
    non_admin = [seg for seg in segments if not _ADMIN_SEGMENT_RE.match(seg)]
    if not non_admin:
        return ""

    idx = 0
    while idx < len(non_admin) - 1 and _LEADING_UNIT_RE.match(non_admin[idx]):
        idx += 1

    for seg in non_admin[idx:]:
        stripped = seg
        while True:
            updated = _REMOVE_LEADING_ADDR_TOKENS_RE.sub("", stripped, count=1).strip()
            if updated == stripped:
                break
            stripped = updated
        street = normalize_street(stripped)
        if street and not street.isdigit():
            return street
    return ""


def _parse_coords(lon_raw: str, lat_raw: str) -> tuple[float, float] | None:
    if not lon_raw or not lat_raw:
        return None
    try:
        x = float(lon_raw.strip())
        y = float(lat_raw.strip())
    except ValueError:
        return None
    if not (math.isfinite(x) and math.isfinite(y)):
        return None
    if not (-180.0 <= x <= 180.0 and -90.0 <= y <= 90.0):
        return None
    return (x, y)


def _in_hanoi_bbox(x: float, y: float) -> bool:
    xmin, ymin, xmax, ymax = HANOI_BBOX
    return xmin <= x <= xmax and ymin <= y <= ymax


def _evaluate_boundary(
    x: float,
    y: float,
    kiem_tra_ranh: str,
    ma_xa_gis: str,
    ma_xa_du_kien: str,
) -> tuple[int, bool, str | None]:
    if not _in_hanoi_bbox(x, y):
        return (0, False, "ngoai_bien")

    ranh = _unescape_formula_prefix(kiem_tra_ranh).strip()
    ranh_upper = ranh.upper()
    ranh_lower = ranh.lower()
    ma_gis = _unescape_formula_prefix(ma_xa_gis).strip()
    ma_exp = _unescape_formula_prefix(ma_xa_du_kien).strip()

    if ranh_upper == "NGOAI_HOAC_HO_RANH":
        return (0, False, "ngoai_bien")
    if ranh_upper == "TREN_BIEN":
        return (10, False, "tren_bien")
    if ranh_upper == "CHONG_LAN":
        return (10, False, "chong_lan_ranh")
    if ranh_lower == "lech_ma_xa" or (ma_exp and ma_gis and ma_exp != ma_gis):
        return (10, False, "lech_ma_xa")
    if ranh_lower == "trong_ha_noi" and _WARD_CODE_RE.fullmatch(ma_gis):
        return (35, True, None)
    return (0, False, "thieu_ma_xa_gis")


def _evaluate_house(q_house: str, c_house: str) -> tuple[int, str]:
    if q_house and c_house:
        if q_house == c_house:
            return (30, "khop_so_nha")
        if (re.fullmatch(r"\d+", q_house) and _house_stem(c_house) == q_house) or (
            re.fullmatch(r"\d+", c_house) and _house_stem(q_house) == c_house
        ):
            return (18, "khop_so_nha_goc")
        return (0, "lech_so_nha")
    if q_house and not c_house:
        return (5, "thieu_so_nha_phan_hoi")
    return (15 if c_house else 10, "dia_chi_tra_khong_co_so_nha")


def _evaluate_street(query_addr: str, q_street: str, c_street: str, c_nhan: str) -> tuple[int, str]:
    if q_street and c_street:
        q_pad = f" {q_street} "
        c_pad = f" {c_street} "
        if q_street == c_street:
            return (25, "khop_duong")
        if min(len(q_street), len(c_street)) >= 4 and (q_pad in c_pad or c_pad in q_pad):
            return (10, "khop_duong_mot_phan")
        q_tokens = set(_TOKEN_RE.findall(q_street))
        c_tokens = set(_TOKEN_RE.findall(c_street))
        if q_tokens and (len(q_tokens & c_tokens) / len(q_tokens)) >= 0.75:
            return (15, "khop_duong_mot_phan")
        return (0, "lech_duong")
    if q_street and not c_street:
        c_nhan_clean = " ".join(_PUNCT_RE.sub(" ", c_nhan).split())
        if f" {q_street} " in f" {c_nhan_clean} ":
            return (12, "thieu_duong_cau_truc")
        return (0, "lech_duong")
    if not q_street and c_street:
        q_clean = " ".join(_PUNCT_RE.sub(" ", flat(_unescape_formula_prefix(query_addr))).split())
        if f" {c_street} " in f" {q_clean} ":
            return (25, "khop_duong")
        return (0, "lech_duong")
    return (5, "thieu_duong_phan_hoi")


def _evaluate_context(query_addr: str, c_nhan: str) -> int:
    q_tokens = {
        tok
        for tok in _TOKEN_RE.findall(flat(_unescape_formula_prefix(query_addr)))
        if tok not in _GENERIC_TOKENS and not tok.isdigit()
    }
    if not q_tokens:
        return 5
    c_tokens = set(_TOKEN_RE.findall(c_nhan))
    return round(10 * len(q_tokens & c_tokens) / len(q_tokens))


def _evaluate_candidate(
    row: dict[str, str],
    row_index: int,
    coords: tuple[float, float],
    query_addr: str,
    ma_xa_du_kien: str,
    q_house: str,
    q_street: str,
) -> _EvaluatedCandidate:
    x, y = coords
    c_house = _normalize_house_token(row.get("so_nha", ""))
    c_street = normalize_street(row.get("duong", ""))
    c_nhan = flat(_unescape_formula_prefix(row.get("nhan", "")))

    boundary_score, boundary_ok, boundary_flag = _evaluate_boundary(
        x, y, row.get("kiem_tra_ranh", ""), row.get("ma_xa_gis", ""), ma_xa_du_kien
    )
    house_score, house_status = _evaluate_house(q_house, c_house)
    street_score, street_status = _evaluate_street(query_addr, q_street, c_street, c_nhan)
    context_score = _evaluate_context(query_addr, c_nhan)
    total = min(100, max(0, boundary_score + house_score + street_score + context_score))

    return _EvaluatedCandidate(
        ung_vien=_unescape_formula_prefix(row.get("ung_vien", "")).strip(),
        lon=x,
        lat=y,
        ma_xa_gis=_unescape_formula_prefix(row.get("ma_xa_gis", "")).strip(),
        kiem_tra_ranh=_unescape_formula_prefix(row.get("kiem_tra_ranh", "")).strip(),
        so_nha=normal(_unescape_formula_prefix(row.get("so_nha", ""))),
        duong=normal(_unescape_formula_prefix(row.get("duong", ""))),
        nhan=normal(_unescape_formula_prefix(row.get("nhan", ""))),
        ghi_cong=normal(_unescape_formula_prefix(row.get("ghi_cong", ""))),
        ngay_tra=normal(_unescape_formula_prefix(row.get("ngay_tra", ""))),
        row_index=row_index,
        score=total,
        boundary_ok=boundary_ok,
        boundary_flag=boundary_flag,
        house_status=house_status,
        street_status=street_status,
    )


def _dedupe_flags(flags: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(f for f in flags if f))


def _pick_source_status(rows: Sequence[dict[str, str]]) -> str:
    statuses = [_unescape_formula_prefix(r.get("phan_loai", "")).strip() for r in rows]
    if "can_duyet" in statuses:
        return "can_duyet"
    if "kiem_tra_thieu_so_nha" in statuses:
        return "kiem_tra_thieu_so_nha"
    for st in statuses:
        if st:
            return st
    return ""


def _fmt_coord(value: float | None) -> str:
    return "" if value is None else f"{value:.7f}".rstrip("0").rstrip(".")


def build_review_queue(rows: Sequence[dict[str, str]]) -> list[dict[str, str]]:
    """Nhóm theo site_id, chọn ứng viên tốt nhất và lập danh sách hàng đợi duyệt."""
    groups: dict[str, list[tuple[int, dict[str, str]]]] = defaultdict(list)
    for idx, raw_row in enumerate(rows):
        clean_row = {k: normal(v) for k, v in raw_row.items() if isinstance(k, str)}
        sid = clean_row.get("site_id", "")
        if not sid:
            raise ValueError(f"Thiếu site_id ở dòng dữ liệu thứ {idx + 1}.")
        groups[sid].append((idx, clean_row))

    site_data: list[dict[str, object]] = []
    name_query_counts: Counter[tuple[str, str]] = Counter()
    query_counts: Counter[str] = Counter()
    ma_so_counts: Counter[str] = Counter()
    best_cand_counts: Counter[str] = Counter()

    for sid, indexed_rows in groups.items():
        first = indexed_rows[0][1]
        group_rows = [r for _, r in indexed_rows]
        ten = _unescape_formula_prefix(first.get("ten", ""))
        ma_so = _unescape_formula_prefix(first.get("ma_so", ""))
        dia_chi_goc = _unescape_formula_prefix(first.get("dia_chi", ""))
        dia_chi_tra = _unescape_formula_prefix(first.get("query", "") or dia_chi_goc)
        ma_xa_du_kien = _unescape_formula_prefix(first.get("ma_xa_du_kien", ""))
        source_status = _pick_source_status(group_rows)
        so_ho_so_raw = _unescape_formula_prefix(first.get("so_ho_so_cung_dia_chi", ""))
        nghi_trung_raw = flat(_unescape_formula_prefix(first.get("nghi_trung_ten_dia_chi", "")))
        ngay_tra_group = next(
            (_unescape_formula_prefix(r.get("ngay_tra", "")) for r in group_rows if r.get("ngay_tra", "")),
            "",
        )

        q_house = extract_house_number(dia_chi_tra)
        q_street = extract_street_name(dia_chi_tra)

        seen_cands: set[str] = set()
        has_dup_candidate_row = False
        has_coord_error = False
        valid: list[_EvaluatedCandidate] = []

        for row_idx, r in indexed_rows:
            cid = _unescape_formula_prefix(r.get("ung_vien", "")).strip()
            lon_raw = _unescape_formula_prefix(r.get("lon", "")).strip()
            lat_raw = _unescape_formula_prefix(r.get("lat", "")).strip()
            row_status = _unescape_formula_prefix(r.get("phan_loai", "")).strip()

            if cid:
                if cid in seen_cands:
                    has_dup_candidate_row = True
                    continue
                seen_cands.add(cid)

            coords = _parse_coords(lon_raw, lat_raw)
            if cid and coords is not None:
                valid.append(
                    _evaluate_candidate(r, row_idx, coords, dia_chi_tra, ma_xa_du_kien, q_house, q_street)
                )
            elif cid or lon_raw or lat_raw or row_status in {"can_duyet", "kiem_tra_thieu_so_nha"}:
                has_coord_error = True

        valid.sort(
            key=lambda c: (
                -c.score,
                not c.boundary_ok,
                c.house_status != "khop_so_nha",
                c.street_status != "khop_duong",
                c.row_index,
                c.ung_vien,
            )
        )
        best = valid[0] if valid else None
        second = valid[1] if len(valid) >= 2 else None
        gap = (best.score - second.score) if (best is not None and second is not None) else None

        ten_key = flat(ten)
        query_key = flat(dia_chi_tra)
        ma_so_key = flat(ma_so)
        if ten_key and query_key:
            name_query_counts[(ten_key, query_key)] += 1
        if query_key:
            query_counts[query_key] += 1
        if ma_so_key:
            ma_so_counts[ma_so_key] += 1
        if best is not None:
            best_cand_counts[best.ung_vien] += 1

        site_data.append(
            {
                "site_id": sid,
                "ten": ten,
                "ma_so": ma_so,
                "dia_chi_goc": dia_chi_goc,
                "dia_chi_tra": dia_chi_tra,
                "ma_xa_du_kien": ma_xa_du_kien,
                "source_status": source_status,
                "so_ho_so_raw": so_ho_so_raw,
                "nghi_trung_raw": nghi_trung_raw,
                "ngay_tra_group": ngay_tra_group,
                "q_house": q_house,
                "q_street": q_street,
                "has_dup_candidate_row": has_dup_candidate_row,
                "has_coord_error": has_coord_error,
                "n_valid": len(valid),
                "best": best,
                "second": second,
                "gap": gap,
                "ten_key": ten_key,
                "query_key": query_key,
                "ma_so_key": ma_so_key,
            }
        )

    ranked_output: list[tuple[tuple[int, int, int, str], dict[str, str]]] = []
    for item in site_data:
        sid = str(item["site_id"])
        ten = str(item["ten"])
        ma_so = str(item["ma_so"])
        dia_chi_goc = str(item["dia_chi_goc"])
        dia_chi_tra = str(item["dia_chi_tra"])
        ma_xa_du_kien = str(item["ma_xa_du_kien"])
        source_status = str(item["source_status"])
        so_ho_so_raw = str(item["so_ho_so_raw"])
        nghi_trung_raw = str(item["nghi_trung_raw"])
        ngay_tra_group = str(item["ngay_tra_group"])
        q_house = str(item["q_house"])
        q_street = str(item["q_street"])
        has_dup_candidate_row = bool(item["has_dup_candidate_row"])
        has_coord_error = bool(item["has_coord_error"])
        n_valid_raw = item["n_valid"]
        n_valid = n_valid_raw if isinstance(n_valid_raw, int) else 0
        best = item["best"]
        second = item["second"]
        gap = item["gap"]
        ten_key = str(item["ten_key"])
        query_key = str(item["query_key"])
        ma_so_key = str(item["ma_so_key"])

        best_c = best if isinstance(best, _EvaluatedCandidate) else None
        second_c = second if isinstance(second, _EvaluatedCandidate) else None
        gap_val = gap if isinstance(gap, int) else None

        dup_flags: list[str] = []
        if nghi_trung_raw == "co" or (ten_key and query_key and name_query_counts[(ten_key, query_key)] > 1):
            dup_flags.append("trung_ten_dia_chi")
        if ma_so_key and ma_so_counts[ma_so_key] > 1:
            dup_flags.append("trung_ma_so")
        if (so_ho_so_raw.isdigit() and int(so_ho_so_raw) > 1) or (query_key and query_counts[query_key] > 1):
            dup_flags.append("cung_dia_chi_tra")
        if best_c is not None and best_cand_counts[best_c.ung_vien] > 1:
            dup_flags.append("trung_ung_vien")
        if has_dup_candidate_row:
            dup_flags.append("trung_dong_ung_vien")
        dup_flags = _dedupe_flags(dup_flags)

        reasons: list[str] = []
        if best_c is None:
            if source_status in PRE_EXCLUDED_STATUSES:
                reasons.extend(["chua_tra", source_status])
            elif source_status == "chua_tra" or (
                not ngay_tra_group and not has_coord_error and source_status != "khong_tim_thay"
            ):
                reasons.append("chua_tra")
            elif source_status == "khong_tim_thay":
                reasons.append("khong_tim_thay")
            if has_coord_error:
                reasons.append("thieu_toa_do")
            if not reasons:
                reasons.append("thieu_toa_do")
        else:
            if best_c.boundary_flag:
                reasons.append(best_c.boundary_flag)
            if best_c.house_status != "khop_so_nha":
                reasons.append(best_c.house_status)
            if best_c.street_status != "khop_duong":
                reasons.append(best_c.street_status)
            if has_coord_error:
                reasons.append("thieu_toa_do")
            if gap_val is not None and gap_val < AMBIGUOUS_GAP:
                reasons.append("ung_vien_sat_nhau")

        is_priority = (
            best_c is not None
            and source_status == "can_duyet"
            and best_c.boundary_ok
            and best_c.house_status == "khop_so_nha"
            and best_c.street_status == "khop_duong"
            and not has_coord_error
            and (gap_val is None or gap_val >= AMBIGUOUS_GAP)
            and not dup_flags
        )
        goi_y = "uu_tien_duyet" if is_priority else "kiem_tra_thu_cong"

        if is_priority and not reasons:
            reasons = ["khop_so_nha_duong_trong_ranh"]
        elif not is_priority:
            reasons.extend(dup_flags)
        reasons = _dedupe_flags(reasons)

        if is_priority:
            priority_group = 0
        elif best_c is not None:
            priority_group = 1
        elif "chua_tra" not in reasons:
            priority_group = 2
        else:
            priority_group = 3

        sort_key = (
            priority_group,
            -(best_c.score if best_c is not None else -1),
            -(gap_val if gap_val is not None else 999),
            sid,
        )

        out_row = {
            "site_id": sid,
            "ten": ten,
            "ma_so": ma_so,
            "trang_thai_duyet": "chua_duyet",
            "goi_y": goi_y,
            "ly_do": ";".join(reasons),
            "co_trung": ";".join(dup_flags),
            "phan_loai_nguon": source_status,
            "dia_chi_goc": dia_chi_goc,
            "dia_chi_tra": dia_chi_tra,
            "dia_chi_phan_hoi": best_c.nhan if best_c is not None else "",
            "so_ung_vien": str(n_valid),
            "ung_vien_tot_nhat": best_c.ung_vien if best_c is not None else "",
            "diem_ung_vien_tot_nhat": str(best_c.score) if best_c is not None else "",
            "ung_vien_thu_hai": second_c.ung_vien if second_c is not None else "",
            "chenh_lech_ung_vien": str(gap_val) if gap_val is not None else "",
            "lon": _fmt_coord(best_c.lon) if best_c is not None else "",
            "lat": _fmt_coord(best_c.lat) if best_c is not None else "",
            "ma_xa_du_kien": ma_xa_du_kien,
            "ma_xa_gis": best_c.ma_xa_gis if best_c is not None else "",
            "kiem_tra_ranh": best_c.kiem_tra_ranh if best_c is not None else "",
            "so_nha_tra": q_house,
            "so_nha_phan_hoi": best_c.so_nha if best_c is not None else "",
            "duong_tra": q_street,
            "duong_phan_hoi": best_c.duong if best_c is not None else "",
            "ngay_tra": best_c.ngay_tra if best_c is not None else ngay_tra_group,
            "ghi_cong": best_c.ghi_cong if best_c is not None else "",
        }
        ranked_output.append((sort_key, out_row))

    ranked_output.sort(key=lambda pair: pair[0])
    return [row for _, row in ranked_output]


def read_candidates(path: Path | str) -> list[dict[str, str]]:
    """Đọc file ung_vien.csv UTF-8-sig và kiểm tra cột bắt buộc, định dạng dòng."""
    src = Path(path)
    rows: list[dict[str, str]] = []
    with src.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = set(reader.fieldnames or [])
        missing = sorted(REQUIRED_COLUMNS - fields)
        if missing:
            raise ValueError(f"CSV thiếu cột bắt buộc: {', '.join(missing)}.")
        for line_no, raw_row in enumerate(reader, 2):
            if None in raw_row:
                raise ValueError(f"Lỗi định dạng CSV ở dòng {line_no}: thừa cột.")
            row = {k: normal(v) for k, v in raw_row.items() if isinstance(k, str)}
            if not row.get("site_id", ""):
                raise ValueError(f"Dòng {line_no} thiếu site_id.")
            rows.append(row)
    return rows


def write_review_queue(input_path: Path | str, output_path: Path | str) -> list[dict[str, str]]:
    """Lập và ghi file CSV hàng đợi duyệt an toàn, từ chối ghi đè file nguồn."""
    src = Path(input_path)
    dst = Path(output_path)
    if src.resolve() == dst.resolve() or (src.exists() and dst.exists() and src.samefile(dst)):
        raise ValueError("Không được ghi đè file nguồn đầu vào.")

    rows = read_candidates(src)
    queue = build_review_queue(rows)

    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for item in queue:
            writer.writerow({k: safe_csv(item.get(k, "")) for k in OUTPUT_FIELDS})
    tmp.replace(dst)
    return queue


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", nargs="?", default="ung_vien.csv", help="Đường dẫn ung_vien.csv UTF-8-sig")
    ap.add_argument(
        "-o",
        "--output",
        default="hang_doi_duyet.csv",
        help="Đường dẫn file CSV hàng đợi duyệt xuất ra",
    )
    args = ap.parse_args(argv)
    queue = write_review_queue(args.input, args.output)
    priority = sum(1 for row in queue if row["goi_y"] == "uu_tien_duyet")
    manual = len(queue) - priority
    print(f"Tổng site: {len(queue)} | Ưu tiên duyệt: {priority} | Kiểm tra thủ công: {manual}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
