"""Hold out named chains across Hanoi. This checks co-location, not future sales."""

import re
from math import ceil

from app.services.address_parts import fold
from app.services.scoring import score_all

CHAIN = re.compile(r"^(?:highlands coffee|the coffee house|phuc long|cong ca ?phe)(?:\b|$)")

# Các cách xếp để so với mô hình, chốt trước khi chạy và luôn báo đủ. Đây là phép thử giải thích,
# không dùng kết quả để chọn lại trọng số: vị trí chuỗi không phải là doanh thu.
VARIANTS = (
    ("Bỏ phần trừ điểm cạnh tranh", {"competition": 0}),
    ("Chỉ quy mô khách", {"access": 0, "demand": 0, "competition": 0}),
    ("Chỉ tiếp cận", {"size": 0, "demand": 0, "competition": 0}),
    ("Chỉ mức ít cạnh tranh", {"size": 0, "access": 0, "demand": 0}),
)


def _variants(areas, held, top):
    """Số bản ghi chuỗi trong nhóm đầu của từng cách xếp, trên cùng tập địa bàn và cùng số nơi."""
    rows = []
    for name, weights in VARIANTS:
        ranking = sorted(score_all(areas, weights), key=lambda r: (-r["score"], r["geo_code"]))
        rows.append(dict(name=name, hits=sum(held[r["geo_code"]] for r in ranking[:top])))
    return rows


def validate(wards, points):
    areas = []
    held = {}
    for w in wards:
        code = w["code"]
        sample = points.get(code, [])
        if len(sample) != w["count"]:
            return None
        withheld = sum(bool(CHAIN.match(fold(p.get("name") or ""))) for p in sample)
        n = len(sample) - withheld
        if n <= 0 or not w.get("population") or not w.get("area"):
            continue
        held[code] = withheld
        areas.append(
            dict(
                geo_code=code,
                name=w["name"],
                area_km2=w["area"],
                population=w["population"],
                n_cafe=n,
                n_education=w["education"],
                n_office=w["office"],
                n_transit=w["transit"],
                demand_index=None,
            )
        )
    if len(areas) < 5:
        return None
    ranking = sorted(
        (r for r in score_all(areas) if r["eligible"]), key=lambda r: (-r["score"], r["geo_code"])
    )
    if not ranking:
        return None
    cutoff = ranking[ceil(len(ranking) * 0.2) - 1]["score"]
    top = [r for r in ranking if r["score"] >= cutoff]
    total = sum(held[r["geo_code"]] for r in ranking)
    hits = sum(held[r["geo_code"]] for r in top)
    codes = {r["geo_code"] for r in ranking}
    dense = sorted(
        (a for a in areas if a["geo_code"] in codes),
        key=lambda a: (-a["population"] / a["area_km2"], a["geo_code"]),
    )[: len(top)]
    density_hits = sum(held[a["geo_code"]] for a in dense)
    top_codes = {r["geo_code"] for r in top}
    ranked = [a for a in areas if a["geo_code"] in codes]

    def top_pct(key):
        return round(
            100 * sum(a[key] for a in ranked if a["geo_code"] in top_codes) / sum(a[key] for a in ranked), 1
        )

    return dict(
        area_pct=top_pct("area_km2"),
        population_pct=top_pct("population"),
        variants=_variants(ranked, held, len(top)),
        eligible=len(ranking),
        sample=total,
        hits=hits,
        top=len(top),
        density_hits=density_hits,
        share=round(100 * hits / total, 1) if total else None,
        baseline=round(100 * len(top) / len(ranking), 1),
        rows=[
            dict(
                code=r["geo_code"],
                name=r["name"],
                held=held[r["geo_code"]],
                top=r["score"] >= cutoff,
                rank=r["rank"],
            )
            for r in ranking
        ],
    )
