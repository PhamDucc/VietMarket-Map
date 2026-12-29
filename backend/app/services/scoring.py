"""Điểm cơ hội thử nghiệm (mục 4.3 báo cáo tuần 1).

Điểm nằm trong thang [0, 100], với base = 0 và áp lực cạnh tranh được đảo chiều
thành đóng góp dương (ít đối thủ hơn -> đóng góp cao hơn).
Mọi chỉ số được chuẩn hóa min-max về [0, 1] trên tập khu vực đủ điều kiện.
Đây là công thức thiết kế thử nghiệm, KHÔNG phải thước đo đã xác thực.

Không phân phối lại trọng số cho từng địa bàn khi thiếu chỉ số: chỉ xếp hạng
các địa bàn đủ dữ liệu trên cùng một tập; địa bàn thiếu được đánh dấu
eligible = False, rank = 0 và không đề xuất ưu tiên. Khi cả tập chưa có dữ liệu
khảo sát nhu cầu (demand), có thể dùng kịch bản chung không có demand cho tất cả
và ghi rõ trong flags.

Kết quả chỉ phục vụ sàng lọc thử nghiệm.
"""

import math
from collections.abc import Mapping, Sequence
from typing import Any

DEFAULT_WEIGHTS: dict[str, float] = {"size": 30.0, "access": 25.0, "demand": 25.0, "competition": 20.0}
POSITIVE = ("size", "access", "demand")
ALL_INDICATORS = ("size", "access", "demand", "competition")

# Mốc tự đặt để rút gọn danh sách xem trước, chưa kiểm định bằng kết quả kinh doanh. Điểm là so sánh tương đối
# (min-max trong tập đủ dữ liệu) nên dưới mốc không có nghĩa là nơi xấu.
PRIORITY_MIN_SCORE = 60.0
PRIORITY_MIN_CONFIDENCE = 0.6
NO_DEMAND_SCENARIO_FLAG = "Chưa có dữ liệu nhu cầu trực tiếp. Tạm loại chỉ tiêu này cho toàn bộ địa bàn."

LABELS = {
    "size": "Quy mô khách mục tiêu (dân số)",
    "access": "Khả năng tiếp cận (trường, văn phòng, giao thông / km²)",
    "demand": "Nhu cầu ghi nhận trực tiếp",
    "competition": "Cạnh tranh thấp (đảo chiều quán cà phê / km²)",
}
SHORT_LABELS = {
    "size": "Quy mô khách",
    "access": "Tiếp cận",
    "demand": "Bằng chứng nhu cầu",
    "competition": "Cạnh tranh (trừ điểm)",
}

STRONG = {
    "size": "đông dân",
    "access": "nhiều trường, văn phòng, bến xe trên km²",
    "demand": "nhu cầu ghi nhận cao",
    "competition": "ít quán cà phê trên km²",
}
WEAK = {
    "size": "dân số thấp hơn nơi dẫn đầu",
    "access": "trường, văn phòng, bến xe trên km² thấp hơn nơi dẫn đầu",
    "demand": "nhu cầu ghi nhận thấp",
    "competition": "đã có nhiều quán cà phê trên km²",
}
ABSENT = {
    "size": "chưa có dân số",
    "access": "chưa có số trường, văn phòng, bến xe trên km²",
    "demand": "chưa có nhu cầu ghi nhận trực tiếp",
    "competition": "dữ liệu chưa ghi quán cà phê nào, không có nghĩa là không có đối thủ",
}

Area = Mapping[str, Any]


def _finite_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    v = float(value)
    return v if math.isfinite(v) else None


def raw_indicators(a: Area) -> dict[str, float | None]:
    area = _finite_or_none(a.get("area_km2"))
    n_edu = _finite_or_none(a.get("n_education"))
    n_office = _finite_or_none(a.get("n_office"))
    n_transit = _finite_or_none(a.get("n_transit"))
    n_cafe = _finite_or_none(a.get("n_cafe"))
    if area is not None and area > 0:
        access = (
            (n_edu + n_office + n_transit) / area
            if n_edu is not None and n_office is not None and n_transit is not None
            else None
        )
        competition = n_cafe / area if n_cafe is not None else None
    else:
        access = None
        competition = None
    return {
        "size": _finite_or_none(a.get("population")),
        "access": access,
        "demand": _finite_or_none(a.get("demand_index")),
        "competition": competition,
    }


def normalize(values: Mapping[str, float | None]) -> dict[str, float | None]:
    cleaned = {k: _finite_or_none(v) for k, v in values.items()}
    present = [v for v in cleaned.values() if v is not None]
    if not present:
        return {k: None for k in values}
    lo, hi = min(present), max(present)
    return {
        k: (None if v is None else (0.5 if hi == lo else (v - lo) / (hi - lo))) for k, v in cleaned.items()
    }


def clean_weights(weights: Mapping[str, float] | None) -> dict[str, float]:
    """Chỉ giữ các khóa hợp lệ; từ chối trọng số âm hoặc không hữu hạn."""
    cleaned: dict[str, float] = {}
    for k, raw_v in (weights or {}).items():
        if isinstance(raw_v, bool):
            raise ValueError(f"Trọng số '{k}' không hợp lệ.")
        v = float(raw_v)
        if not math.isfinite(v) or v < 0:
            raise ValueError(f"Trọng số '{k}' phải là số hữu hạn và không âm.")
        if k in DEFAULT_WEIGHTS:
            cleaned[k] = v
    return cleaned


def resolve_weights(weights: Mapping[str, float] | None) -> dict[str, float]:
    """Gộp trọng số mặc định và kiểm tra tổng trọng số phải dương, hữu hạn."""
    merged = {**DEFAULT_WEIGHTS, **clean_weights(weights)}
    total = sum(merged.values())
    if not math.isfinite(total) or total <= 0:
        raise ValueError("Tổng trọng số phải lớn hơn 0 và hữu hạn.")
    return merged


def _round_contributions(raw_contrib: Mapping[str, float]) -> tuple[float, dict[str, float]]:
    if not raw_contrib:
        return (0.0, {})
    raw_total = sum(raw_contrib.values())
    target_tenths = min(1000, max(0, round(raw_total * 10)))
    floors = {k: math.floor(v * 10) for k, v in raw_contrib.items()}
    remainders = {k: (v * 10) - floors[k] for k, v in raw_contrib.items()}
    diff = target_tenths - sum(floors.values())
    if diff > 0:
        for k in sorted(raw_contrib, key=lambda key: (-remainders[key], key))[:diff]:
            floors[k] += 1
    elif diff < 0:
        candidates = [k for k in raw_contrib if floors[k] > 0]
        for k in sorted(candidates, key=lambda key: (remainders[key], key))[:-diff]:
            floors[k] -= 1
    rounded = {k: round(floors[k] / 10, 1) for k in raw_contrib}
    score = round(target_tenths / 10, 1)
    return (score, rounded)


def _recommendation(eligible: bool, missing: Sequence[str], score: float, conf: float) -> tuple[str, str]:
    """(nhóm, nhãn). Tách điểm thấp với chưa đủ dữ liệu: nơi thiếu dữ liệu không bị coi là kém."""
    if not eligible:
        return "unknown", "Chưa đủ dữ liệu để kết luận"
    if score < PRIORITY_MIN_SCORE:
        return "below", f"Điểm dưới ngưỡng {PRIORITY_MIN_SCORE:.0f}"
    if missing or conf < PRIORITY_MIN_CONFIDENCE:
        return "ahead", "Nên khảo sát tiếp, số liệu chưa chắc"
    return "ahead", "Nên khảo sát trước"


def _reason(
    status: str, shares: Mapping[str, float], contrib: Mapping[str, float], absent: Sequence[str]
) -> str:
    """Yếu tố quyết định nhất: đóng góp nhiều điểm nhất, hoặc làm mất nhiều điểm nhất so với mức tối đa."""
    if status == "unknown":
        return "Lý do: " + "; ".join(ABSENT[k] for k in absent) + "."
    if status == "ahead":
        return f"Mạnh nhất: {STRONG[max(contrib, key=lambda k: contrib[k])]}."
    return f"Mất điểm nhiều nhất: {WEAK[max(contrib, key=lambda k: shares[k] - contrib[k])]}."


def scenario_shares(areas: Sequence[Area], weights: Mapping[str, float] | None = None) -> dict[str, float]:
    """Phần trăm thật sự của từng chỉ tiêu, cộng lại bằng 100. Bỏ nhu cầu trực tiếp khi cả tập chưa có số liệu."""
    w = resolve_weights(weights)
    others = {k: v for k, v in w.items() if k != "demand"}
    if sum(others.values()) > 0 and all(raw_indicators(a)["demand"] is None for a in areas):
        w = others
    total = sum(w.values())
    return {k: 100.0 * v / total for k, v in w.items()}


def score_all(areas: Sequence[Area], weights: Mapping[str, float] | None = None) -> list[dict[str, Any]]:
    w = resolve_weights(weights)
    if not areas:
        return []

    raw = {a["geo_code"]: raw_indicators(a) for a in areas}
    requested_keys = [k for k in ALL_INDICATORS if w[k] > 0]
    other_active = [k for k in requested_keys if k != "demand"]
    no_demand_scenario = (
        ("demand" in requested_keys) and bool(other_active) and all(raw[c]["demand"] is None for c in raw)
    )
    scenario_keys = other_active if no_demand_scenario else requested_keys
    scenario_total = sum(w[k] for k in scenario_keys)
    shares = {k: 100.0 * (w[k] / scenario_total) for k in scenario_keys}

    eligible_codes = [
        a["geo_code"] for a in areas if all(raw[a["geo_code"]][k] is not None for k in scenario_keys)
    ]
    eligible_set = set(eligible_codes)
    norms = {k: normalize({c: raw[c][k] for c in eligible_codes}) for k in scenario_keys}
    requested_total = sum(w.values())

    out: list[dict[str, Any]] = []
    for a in areas:
        c = a["geo_code"]
        is_eligible = c in eligible_set
        missing = [k for k in requested_keys if raw[c][k] is None]

        if is_eligible:
            raw_contrib: dict[str, float] = {}
            for k in scenario_keys:
                nv = norms[k][c]
                if nv is None:
                    continue
                factor = (1.0 - nv) if k == "competition" else nv
                raw_contrib[k] = shares[k] * factor
            score, contrib = _round_contributions(raw_contrib)
        else:
            score, contrib = 0.0, {}

        base = 0.0
        present_w = sum(w[k] for k in requested_keys if raw[c][k] is not None)
        completeness = present_w / requested_total
        n_poi = int(a.get("n_poi") or 0)
        n_verified = int(a.get("n_verified") or 0)
        verified_share = min(1.0, max(0.0, n_verified / n_poi)) if n_poi > 0 else 0.0
        conf = 0.7 * completeness + 0.3 * verified_share

        flags: list[str] = []
        if no_demand_scenario:
            flags.append(NO_DEMAND_SCENARIO_FLAG)
        if a.get("pop_status") == "demo":
            conf *= 0.3
            flags.append("Dữ liệu dân số là dữ liệu demo")
        elif a.get("pop_status") == "modeled":
            conf *= 0.8
            flags.append("Dân số là ước tính từ mô hình")
        for k in missing:
            flags.append(f"Thiếu dữ liệu: {LABELS[k]}")
        if not is_eligible:
            flags.append("Không đủ dữ liệu để xếp hạng cùng tập")
        if n_poi > 0 and verified_share < 0.1:
            flags.append("Điểm bán chưa được xác minh thực địa")

        conf_rounded = round(max(0.0, min(1.0, conf)), 2)
        label = "cao" if conf_rounded >= 0.75 else "trung bình" if conf_rounded >= 0.5 else "thấp"
        status, rec = _recommendation(is_eligible, missing, score, conf_rounded)
        absent = [k for k in scenario_keys if raw[c][k] is None]

        out.append(
            {
                "geo_code": c,
                "name": a["name"],
                "eligible": is_eligible,
                "score": score,
                "confidence": conf_rounded,
                "confidence_label": label,
                "status": status,
                "recommendation": rec,
                "reason": _reason(status, shares, contrib, absent),
                "contributions": contrib,
                "base": base,
                "missing": missing,
                "flags": flags,
                "raw": raw[c],
            }
        )

    out.sort(key=lambda r: (not r["eligible"], -r["score"], r["name"], r["geo_code"]))
    next_rank = 1
    for r in out:
        if r["eligible"]:
            r["rank"] = next_rank
            next_rank += 1
        else:
            r["rank"] = 0
    return out


def rank_with_sensitivity(areas: Sequence[Area], weights: Mapping[str, float] | None) -> list[dict[str, Any]]:
    """Xếp hạng theo trọng số người dùng, kèm thay đổi hạng so với trọng số mặc định."""
    current = score_all(areas, weights)
    default = {r["geo_code"]: r["rank"] for r in score_all(areas, None)}
    for r in current:
        default_rank = default[r["geo_code"]]
        r["rank_default"] = default_rank
        r["rank_change"] = (default_rank - r["rank"]) if (r["rank"] > 0 and default_rank > 0) else 0
    return current
