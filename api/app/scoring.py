"""Điểm cơ hội thử nghiệm (mục 4.3 báo cáo tuần 1).

Điểm = 30% quy mô khách + 25% tiếp cận + 25% bằng chứng nhu cầu - 20% áp lực cạnh tranh.
Mọi chỉ số được chuẩn hóa min-max về [0,1] trên tập khu vực đang xét. Đây là công thức
thiết kế thử nghiệm, KHÔNG phải thước đo đã xác thực.

Chỉ số thiếu dữ liệu (None) bị loại khỏi điểm; phần trọng số còn lại được nâng lên cho đủ
tổng trọng số dương để các khu vực so sánh được với nhau, và độ tin cậy bị giảm tương ứng.
"""
DEFAULT_WEIGHTS = {"size": 30.0, "access": 25.0, "demand": 25.0, "competition": 20.0}

LABELS = {
    "size": "Quy mô khách mục tiêu (dân số)",
    "access": "Khả năng tiếp cận (trường, văn phòng, giao thông / km²)",
    "demand": "Bằng chứng nhu cầu (khảo sát)",
    "competition": "Áp lực cạnh tranh (quán cà phê / km²)",
}


def raw_indicators(a):
    area = a["area_km2"] or 0
    dens = (lambda n: n / area) if area > 0 else (lambda n: None)
    anchors = a["n_education"] + a["n_office"] + a["n_transit"]
    return {
        "size": a["population"],
        "access": dens(anchors),
        "demand": a["demand_index"],
        "competition": dens(a["n_cafe"]),
    }


def _norm(values):
    present = [v for v in values.values() if v is not None]
    if not present:
        return {k: None for k in values}
    lo, hi = min(present), max(present)
    return {k: (None if v is None else (0.5 if hi == lo else (v - lo) / (hi - lo)))
            for k, v in values.items()}


def score_all(areas, weights=None):
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    w_pos = w["size"] + w["access"] + w["demand"]
    w_c = w["competition"]
    raw = {a["geo_code"]: raw_indicators(a) for a in areas}
    norms = {k: _norm({c: raw[c][k] for c in raw}) for k in DEFAULT_WEIGHTS}

    out = []
    for a in areas:
        c = a["geo_code"]
        n = {k: norms[k][c] for k in DEFAULT_WEIGHTS}
        avail_pos = [k for k in ("size", "access", "demand") if n[k] is not None and w[k] > 0]
        avail_w = sum(w[k] for k in avail_pos)
        total = w_pos + w_c
        contrib = {}
        for k in avail_pos:
            contrib[k] = 100 * (w_pos * w[k] / avail_w * n[k]) / total if total else 0
        comp_n = n["competition"] if n["competition"] is not None else 0
        contrib["competition"] = -100 * (w_c * comp_n) / total if total else 0
        base = 100 * w_c / total if total else 0
        score = base + sum(contrib.values())

        missing = [k for k in ("size", "access", "demand") if n[k] is None and w[k] > 0]
        completeness = (avail_w / w_pos) if w_pos > 0 else 1.0
        n_poi = a["n_poi"]
        verified_share = (a["n_verified"] / n_poi) if n_poi else 0.0
        conf = 0.7 * completeness + 0.3 * verified_share
        flags = []
        if a.get("pop_status") == "demo":
            conf *= 0.3
            flags.append("Dữ liệu dân số là dữ liệu demo")
        elif a.get("pop_status") == "modeled":
            conf *= 0.8
            flags.append("Dân số là ước tính từ mô hình")
        for k in missing:
            flags.append(f"Thiếu dữ liệu: {LABELS[k]}")
        if n_poi and verified_share < 0.1:
            flags.append("Điểm bán chưa được xác minh thực địa")
        label = "cao" if conf >= 0.75 else "trung bình" if conf >= 0.5 else "thấp"
        out.append({
            "geo_code": c, "name": a["name"], "score": round(score, 1),
            "confidence": round(conf, 2), "confidence_label": label,
            "recommendation": "Khảo sát tiếp" if conf < 0.6 else "Ưu tiên khảo sát thực địa",
            "contributions": {k: round(v, 1) for k, v in contrib.items()},
            "base": round(base, 1), "missing": missing, "flags": flags,
            "raw": raw[c],
        })
    out.sort(key=lambda r: (-r["score"], r["name"]))
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def rank_with_sensitivity(areas, weights):
    current = score_all(areas, weights)
    default = {r["geo_code"]: r["rank"] for r in score_all(areas, None)}
    for r in current:
        r["rank_default"] = default[r["geo_code"]]
        r["rank_change"] = default[r["geo_code"]] - r["rank"]  # > 0: lên hạng so với trọng số mặc định
    return current
