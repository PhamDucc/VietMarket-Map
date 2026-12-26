"""Hold out named chains across Hanoi. This checks co-location, not future sales."""

import re
from math import ceil

from app.services.address_parts import fold
from app.services.scoring import score_all

CHAIN = re.compile(r"^(?:highlands coffee|the coffee house|phuc long|cong ca ?phe)(?:\b|$)")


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
    return dict(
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
