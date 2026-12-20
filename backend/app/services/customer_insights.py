"""Tổng hợp khảo sát khách hàng ẩn danh theo từng cụm khu vực Cầu Giấy (thuần Python).

Chỉ đọc các cột ẩn danh nằm trong ALLOWED_COLUMNS, loại trùng lặp, thiếu đồng ý
và sai độ tuổi mục tiêu (18-35). Kết quả chỉ gồm số liệu thống kê tổng hợp,
không bao giờ trả về response_id, dòng thô hay dữ liệu định danh cá nhân (PII).
"""

import math
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

MIN_AGE = 18
MAX_AGE = 35
FREQUENT_BUYER_MIN_PER_WEEK = 3.0
FAST_WAIT_MAX_MIN = 5.0
MAX_FREQUENCY_PER_WEEK = 35.0
MAX_PRICE_VND = 1_000_000.0
MAX_WAIT_TIME_MIN = 120.0

ALLOWED_COLUMNS: tuple[str, ...] = (
    "response_id",
    "consent",
    "age",
    "segment",
    "cluster",
    "frequency_per_week",
    "peak_time_slot",
    "usual_price_vnd",
    "max_price_vnd",
    "wait_time_min",
    "unmet_needs",
    "wants",
)
_FINGERPRINT_COLUMNS: tuple[str, ...] = tuple(c for c in ALLOWED_COLUMNS if c != "response_id")

CLUSTER_LABELS: dict[str, str] = {
    "xuan_thuy_dai_hoc": "Xuân Thủy – ĐH Quốc gia / ĐH Sư phạm",
    "duy_tan_van_phong": "Duy Tân – Trần Thái Tông",
    "cau_giay_trung_tam": "Trục Cầu Giấy – Công viên Cầu Giấy",
    "trung_kinh_yen_hoa": "Trung Kính – Yên Hòa / Vũ Phạm Hàm",
    "hoang_quoc_viet": "Hoàng Quốc Việt – Nghĩa Tân",
    "chua_ha_tran_dang_ninh": "Chùa Hà – Trần Đăng Ninh – Nguyễn Khánh Toàn",
}

SEGMENT_LABELS: dict[str, str] = {
    "student": "Sinh viên",
    "office_worker": "Người đi làm / văn phòng",
    "other": "Khác",
}
_SEGMENT_ORDER: tuple[str, ...] = ("student", "office_worker", "other")

_AFFIRMATIVE_CONSENT: frozenset[str] = frozenset({"yes", "y", "true", "1", "co", "dong_y", "dong y", "agree"})

_SEGMENT_ALIASES: dict[str, str] = {
    "student": "student",
    "sinh_vien": "student",
    "sinh vien": "student",
    "sv": "student",
    "office_worker": "office_worker",
    "office": "office_worker",
    "worker": "office_worker",
    "di_lam": "office_worker",
    "di lam": "office_worker",
    "nguoi_di_lam": "office_worker",
    "nguoi di lam": "office_worker",
    "van_phong": "office_worker",
    "van phong": "office_worker",
    "nhan_vien": "office_worker",
    "nhan vien": "office_worker",
    "nhan_vien_van_phong": "office_worker",
    "nhan vien van phong": "office_worker",
    "other": "other",
    "khac": "other",
}

_CLUSTER_ALIASES: dict[str, str] = {
    "xuan_thuy_dai_hoc": "xuan_thuy_dai_hoc",
    "xuan_thuy": "xuan_thuy_dai_hoc",
    "dai_hoc_quoc_gia": "xuan_thuy_dai_hoc",
    "dhqg": "xuan_thuy_dai_hoc",
    "dhsp": "xuan_thuy_dai_hoc",
    "duy_tan_van_phong": "duy_tan_van_phong",
    "duy_tan": "duy_tan_van_phong",
    "tran_thai_tong": "duy_tan_van_phong",
    "cau_giay_trung_tam": "cau_giay_trung_tam",
    "cau_giay": "cau_giay_trung_tam",
    "cong_vien_cau_giay": "cau_giay_trung_tam",
    "trung_kinh_yen_hoa": "trung_kinh_yen_hoa",
    "trung_kinh": "trung_kinh_yen_hoa",
    "yen_hoa": "trung_kinh_yen_hoa",
    "vu_pham_ham": "trung_kinh_yen_hoa",
    "hoang_quoc_viet": "hoang_quoc_viet",
    "nghia_tan": "hoang_quoc_viet",
    "chua_ha_tran_dang_ninh": "chua_ha_tran_dang_ninh",
    "chua_ha": "chua_ha_tran_dang_ninh",
    "tran_dang_ninh": "chua_ha_tran_dang_ninh",
    "nguyen_khanh_toan": "chua_ha_tran_dang_ninh",
}

_PEAK_SLOT_ALIASES: dict[str, str] = {
    "morning": "morning",
    "sang": "morning",
    "buoi_sang": "morning",
    "07_10": "morning",
    "noon": "noon",
    "lunch": "noon",
    "trua": "noon",
    "buoi_trua": "noon",
    "11_13": "noon",
    "afternoon": "afternoon",
    "chieu": "afternoon",
    "buoi_chieu": "afternoon",
    "13_17": "afternoon",
    "evening": "evening",
    "night": "evening",
    "toi": "evening",
    "buoi_toi": "evening",
    "17_22": "evening",
}

_TAG_ALIASES: dict[str, str] = {
    "cho_lau": "long_wait",
    "xep_hang_lau": "long_wait",
    "high_price": "high_price",
    "gia_cao": "high_price",
    "dat": "high_price",
    "long_wait": "long_wait",
    "no_parking": "no_parking",
    "khong_co_cho_dung": "no_parking",
    "kho_dung_xe": "no_parking",
    "it_lua_chon_it_duong": "low_sugar_options",
    "thieu_lua_chon_it_duong": "low_sugar_options",
    "low_sugar_options": "low_sugar_options",
    "giao_nhanh": "fast_service",
    "phuc_vu_nhanh": "fast_service",
    "fast_service": "fast_service",
    "uu_dai_combo": "combo_discount",
    "combo_re": "combo_discount",
    "combo_discount": "combo_discount",
    "chat_luong_on_dinh": "consistent_quality",
    "consistent_quality": "consistent_quality",
    "mo_cua_som": "early_opening",
    "early_opening": "early_opening",
    "dat_truoc_online": "mobile_preorder",
    "mobile_preorder": "mobile_preorder",
    "gan_truong_van_phong": "near_route",
    "tien_duong": "near_route",
    "near_route": "near_route",
}

_THOUSANDS_RE = re.compile(r"^\d{1,3}(?:[.,_\s]\d{3})+$")
_INT_AGE_RE = re.compile(r"^\d+$")
_SLUG_STRIP_RE = re.compile(r"[^a-z0-9]+")
_MULTI_SPLIT_RE = re.compile(r"[;|]")
_DIGIT_SEPARATORS_RE = re.compile(r"[\s.\-()]")
_LONG_DIGITS_RE = re.compile(r"\d{9,}")
_MAX_TAG_LEN = 60
_MAX_CLUSTER_SLUG_LEN = 64


@dataclass(frozen=True, slots=True)
class _ParsedRow:
    segment: str | None
    cluster: str | None
    frequency_per_week: float | None
    peak_time_slots: frozenset[str]
    usual_price_vnd: float | None
    max_price_vnd: float | None
    wait_time_min: float | None
    unmet_needs: frozenset[str]
    wants: frozenset[str]


def _fold_ascii(value: str) -> str:
    replaced = value.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFKD", replaced)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return ascii_only.lower().strip()


def _fold_key(value: str) -> str:
    return re.sub(r"\s+", " ", _fold_ascii(value))


def _slugify(value: str) -> str:
    return _SLUG_STRIP_RE.sub("_", _fold_ascii(value)).strip("_")


def _is_pii_like(raw_text: str) -> bool:
    stripped = raw_text.strip()
    if not stripped:
        return True
    if "@" in stripped or len(stripped) > _MAX_TAG_LEN:
        return True
    compact = _DIGIT_SEPARATORS_RE.sub("", stripped)
    return bool(_LONG_DIGITS_RE.search(compact))


def _normalize_row(raw_row: dict[str, str]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for key, val in raw_row.items():
        if not isinstance(key, str):
            continue
        clean_key = key.lstrip("\ufeff").strip().lower()
        if clean_key not in ALLOWED_COLUMNS:
            continue
        normalized[clean_key] = "" if val is None else str(val).strip()
    return normalized


def _parse_float_in_range(raw: str, *, lo: float, hi: float, inclusive_lo: bool = True) -> float | None:
    if not raw:
        return None
    try:
        value = float(raw.replace(",", ".")) if raw.count(",") == 1 and "." not in raw else float(raw)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    lower_ok = value >= lo if inclusive_lo else value > lo
    if not lower_ok or value > hi:
        return None
    return value


def _parse_price_vnd(raw: str) -> float | None:
    if not raw:
        return None
    cleaned = raw.strip()
    if _THOUSANDS_RE.fullmatch(cleaned):
        cleaned = re.sub(r"[.,_\s]", "", cleaned)
    try:
        value = float(cleaned)
    except ValueError:
        return None
    if not math.isfinite(value) or value <= 0.0 or value > MAX_PRICE_VND:
        return None
    return value


def _parse_segment(raw: str) -> str | None:
    if not raw:
        return None
    key = _fold_key(raw)
    slug = _slugify(raw)
    return _SEGMENT_ALIASES.get(key) or _SEGMENT_ALIASES.get(slug) or "other"


def _parse_cluster(raw: str) -> str | None:
    if not raw:
        return None
    slug = _slugify(raw)
    if slug in _CLUSTER_ALIASES:
        return _CLUSTER_ALIASES[slug]
    if _is_pii_like(raw) or not slug or len(slug) > _MAX_CLUSTER_SLUG_LEN:
        return None
    return None


def _parse_peak_slots(raw: str) -> frozenset[str]:
    if not raw:
        return frozenset()
    slots: set[str] = set()
    for part in _MULTI_SPLIT_RE.split(raw):
        token = part.strip()
        if not token:
            continue
        code = _PEAK_SLOT_ALIASES.get(_fold_key(token)) or _PEAK_SLOT_ALIASES.get(_slugify(token))
        if code:
            slots.add(code)
    return frozenset(slots)


def _parse_tags(raw: str) -> frozenset[str]:
    if not raw:
        return frozenset()
    tags: set[str] = set()
    for part in _MULTI_SPLIT_RE.split(raw):
        token = part.strip()
        if not token or _is_pii_like(token):
            continue
        slug = _slugify(token)
        if not slug:
            continue
        canonical = _TAG_ALIASES.get(slug, "")
        if canonical and len(canonical) <= _MAX_TAG_LEN:
            tags.add(canonical)
    return frozenset(tags)


def _safe_rate(count: int, denom: int) -> float | None:
    if denom <= 0:
        return None
    return round(count / denom, 4)


def _summarize_multi(records: list[_ParsedRow], field: str) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    n = 0
    for rec in records:
        values: frozenset[str] = getattr(rec, field)
        if values:
            n += 1
            counts.update(values)
    items = [
        {"code": code, "count": cnt, "rate": _safe_rate(cnt, n)}
        for code, cnt in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return {"n": n, "items": items}


def _summarize_price(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"n": 0, "median": None, "min": None, "max": None}
    return {
        "n": len(values),
        "median": round(float(statistics.median(values)), 1),
        "min": round(min(values), 1),
        "max": round(max(values), 1),
    }


def _segment_sort_key(seg: str) -> tuple[int, str]:
    try:
        idx = _SEGMENT_ORDER.index(seg)
    except ValueError:
        idx = len(_SEGMENT_ORDER)
    return (idx, seg)


def _aggregate(records: list[_ParsedRow], *, include_segments: bool = False) -> dict[str, Any]:
    seg_counts = Counter(rec.segment for rec in records if rec.segment is not None)
    seg_n = sum(seg_counts.values())
    freq_values = [rec.frequency_per_week for rec in records if rec.frequency_per_week is not None]
    usual_prices = [rec.usual_price_vnd for rec in records if rec.usual_price_vnd is not None]
    max_prices = [rec.max_price_vnd for rec in records if rec.max_price_vnd is not None]
    wait_values = [rec.wait_time_min for rec in records if rec.wait_time_min is not None]

    peak_summary = _summarize_multi(records, "peak_time_slots")
    unmet_summary = _summarize_multi(records, "unmet_needs")
    wants_summary = _summarize_multi(records, "wants")

    freq_buckets = {"0": 0, "1_2": 0, "3_4": 0, "5_plus": 0}
    frequent_count = 0
    for f in freq_values:
        if f >= FREQUENT_BUYER_MIN_PER_WEEK:
            frequent_count += 1
        if f == 0:
            freq_buckets["0"] += 1
        elif f < 3:
            freq_buckets["1_2"] += 1
        elif f < 5:
            freq_buckets["3_4"] += 1
        else:
            freq_buckets["5_plus"] += 1

    within_5_count = sum(1 for w in wait_values if w <= FAST_WAIT_MAX_MIN)

    result: dict[str, Any] = {
        "valid_rows": len(records),
        "question_sample_sizes": {
            "segment": seg_n,
            "cluster": sum(1 for rec in records if rec.cluster is not None),
            "frequency_per_week": len(freq_values),
            "peak_time_slot": peak_summary["n"],
            "usual_price_vnd": len(usual_prices),
            "max_price_vnd": len(max_prices),
            "wait_time_min": len(wait_values),
            "unmet_needs": unmet_summary["n"],
            "wants": wants_summary["n"],
        },
        "segment_distribution": {
            seg: {"count": seg_counts[seg], "rate": _safe_rate(seg_counts[seg], seg_n)}
            for seg in sorted(seg_counts, key=_segment_sort_key)
        },
        "frequency": {
            "n": len(freq_values),
            "mean_per_week": round(sum(freq_values) / len(freq_values), 2) if freq_values else None,
            "median_per_week": round(float(statistics.median(freq_values)), 2) if freq_values else None,
            "frequent_buyers_count": frequent_count,
            "frequent_buyers_rate": _safe_rate(frequent_count, len(freq_values)),
            "distribution": freq_buckets,
        },
        "price_vnd": {
            "usual": _summarize_price(usual_prices),
            "max_willing": _summarize_price(max_prices),
        },
        "wait_time_min": {
            "n": len(wait_values),
            "mean": round(sum(wait_values) / len(wait_values), 2) if wait_values else None,
            "median": round(float(statistics.median(wait_values)), 2) if wait_values else None,
            "max": round(max(wait_values), 2) if wait_values else None,
            "within_5_min_rate": _safe_rate(within_5_count, len(wait_values)),
        },
        "peak_time_slots": peak_summary,
        "unmet_needs": unmet_summary,
        "wants": wants_summary,
    }

    if include_segments:
        by_seg: dict[str, list[_ParsedRow]] = defaultdict(list)
        for rec in records:
            if rec.segment is not None:
                by_seg[rec.segment].append(rec)
        result["by_segment"] = {
            seg: {
                "label": SEGMENT_LABELS.get(seg, seg),
                "share": _safe_rate(len(by_seg[seg]), seg_n),
                **_aggregate(by_seg[seg], include_segments=False),
            }
            for seg in sorted(by_seg, key=_segment_sort_key)
        }
    return result


def summarize(rows: list[dict[str, str]]) -> dict[str, Any]:
    """Làm sạch và tổng hợp danh sách phiếu khảo sát ẩn danh theo từng cụm Cầu Giấy."""
    seen_ids: set[str] = set()
    seen_fingerprints: set[tuple[str, ...]] = set()
    excluded_reasons = {
        "duplicate": 0,
        "missing_consent": 0,
        "invalid_age": 0,
    }
    valid_records: list[_ParsedRow] = []

    for raw_row in rows:
        row = _normalize_row(raw_row)

        rid = row.get("response_id", "").lower()
        if rid:
            if rid in seen_ids:
                excluded_reasons["duplicate"] += 1
                continue
            seen_ids.add(rid)
        else:
            fp = tuple(row.get(col, "").lower() for col in _FINGERPRINT_COLUMNS)
            if fp in seen_fingerprints:
                excluded_reasons["duplicate"] += 1
                continue
            seen_fingerprints.add(fp)

        if _fold_key(row.get("consent", "")) not in _AFFIRMATIVE_CONSENT:
            excluded_reasons["missing_consent"] += 1
            continue

        age_raw = row.get("age", "")
        if len(age_raw) > 3 or not _INT_AGE_RE.fullmatch(age_raw):
            excluded_reasons["invalid_age"] += 1
            continue
        age = int(age_raw)
        if not (MIN_AGE <= age <= MAX_AGE):
            excluded_reasons["invalid_age"] += 1
            continue

        valid_records.append(
            _ParsedRow(
                segment=_parse_segment(row.get("segment", "")),
                cluster=_parse_cluster(row.get("cluster", "")),
                frequency_per_week=_parse_float_in_range(
                    row.get("frequency_per_week", ""),
                    lo=0.0,
                    hi=MAX_FREQUENCY_PER_WEEK,
                ),
                peak_time_slots=_parse_peak_slots(row.get("peak_time_slot", "")),
                usual_price_vnd=_parse_price_vnd(row.get("usual_price_vnd", "")),
                max_price_vnd=_parse_price_vnd(row.get("max_price_vnd", "")),
                wait_time_min=_parse_float_in_range(
                    row.get("wait_time_min", ""),
                    lo=0.0,
                    hi=MAX_WAIT_TIME_MIN,
                ),
                unmet_needs=_parse_tags(row.get("unmet_needs", "")),
                wants=_parse_tags(row.get("wants", "")),
            )
        )

    cluster_groups: dict[str, list[_ParsedRow]] = defaultdict(list)
    segment_groups: dict[str, list[_ParsedRow]] = defaultdict(list)
    for rec in valid_records:
        if rec.cluster is not None:
            cluster_groups[rec.cluster].append(rec)
        if rec.segment is not None:
            segment_groups[rec.segment].append(rec)

    seg_total = sum(len(items) for items in segment_groups.values())
    excluded_total = sum(excluded_reasons.values())

    return {
        "sample": {
            "total_rows": len(rows),
            "valid_rows": len(valid_records),
            "excluded_rows": excluded_total,
            "excluded_reasons": excluded_reasons,
        },
        "age_range": {"min": MIN_AGE, "max": MAX_AGE},
        "overall": _aggregate(valid_records, include_segments=False),
        "by_cluster": {
            cluster: {
                "label": CLUSTER_LABELS.get(cluster, cluster),
                **_aggregate(cluster_groups[cluster], include_segments=True),
            }
            for cluster in sorted(cluster_groups)
        },
        "by_segment": {
            seg: {
                "label": SEGMENT_LABELS.get(seg, seg),
                "share": _safe_rate(len(segment_groups[seg]), seg_total),
                **_aggregate(segment_groups[seg], include_segments=False),
            }
            for seg in sorted(segment_groups, key=_segment_sort_key)
        },
    }
