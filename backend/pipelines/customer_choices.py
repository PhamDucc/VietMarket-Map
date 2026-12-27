"""Transparent, within-type area comparisons. No inferred sales or survey labels."""

from bisect import bisect_left, bisect_right
from typing import Any, Literal, get_args

Segment = Literal["office", "education", "transit"]
SEGMENTS: tuple[Segment, ...] = get_args(Segment)
WEIGHTS = (35, 55, 75)


def choices(rows):
    result: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for kind in ("Phường", "Xã"):
        peers = [
            r
            for r in rows
            if r["name"].startswith(kind + " ")
            and all((r.get(k) or 0) > 0 for k in ("area", "population", "count"))
        ]
        result[kind] = {}
        for key in SEGMENTS:
            items = []
            for r in peers:
                if not r.get(key):
                    continue
                items.append(
                    dict(
                        code=r["code"],
                        name=r["name"],
                        access=r[key] / r["area"],
                        population=r["population"] / r["area"],
                        supply=r["count"] * 10000 / r["population"],
                        count=r["count"],
                        uncertain=r.get("uncertain"),
                    )
                )
            if len(items) < 3:
                result[kind][key] = []
                continue
            for field in ("access", "population", "supply"):
                values = sorted(x[field] for x in items)
                for x in items:
                    value = x[field]
                    rank = (bisect_left(values, value) + bisect_right(values, value) - 1) / (
                        2 * (len(values) - 1)
                    )
                    x[field + "_rank"] = rank
                    x[field] = round(value, 2)
            for x in items:
                x["scores"] = []
                x["ranks"] = []
            for weight in WEIGHTS:
                for x in items:
                    score = (
                        weight * x["access_rank"]
                        + (100 - weight) * (x["population_rank"] + 1 - x["supply_rank"]) / 2
                    )
                    x["scores"].append(round(score, 2))
                scores = sorted(x["scores"][-1] for x in items)
                for x in items:
                    x["ranks"].append(1 + len(items) - bisect_right(scores, x["scores"][-1]))
            for x in items:
                for field in ("access", "population", "supply"):
                    del x[field + "_rank"]
            result[kind][key] = items
    return dict(weights=WEIGHTS, groups=result)
