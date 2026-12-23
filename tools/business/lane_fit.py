"""Infer only bounded estimates, never extrapolate from a lone lane midpoint."""

from collections import defaultdict
from statistics import median

import shapely as sh
from alley_points import canonical
from location_checks import OLD
from place_index import meters


def fit(graph, route, number, suffix, ignore=None, *, local=False):
    if not route or not OLD.search(suffix):
        return None
    label = canonical(route["label"])
    address = f"Số {number} {label}, {suffix.lstrip(', ')}"
    return graph.estimate(
        {"dia_chi": address, "location": route},
        ignore=ignore,
        bounded=True,
        local=local,
    )


def holdout(graph, examples):
    errors = defaultdict(list)
    seen = set()
    for route, suffix in examples:
        label = canonical(route["label"])
        for number, items in graph.houses.get(label, {}).items():
            if len(items) != 1 or not number.isdigit() or items[0][0] in seen:
                continue
            actual = items[0]
            direct = fit(graph, route, number, suffix)
            if not direct or direct["method"] != "alley_number":
                continue
            seen.add(actual[0])
            pred = fit(graph, route, number, suffix, number)
            if pred and actual[0] not in pred["osm_ids"]:
                errors[pred["reason"]].append(
                    meters(actual, sh.from_wkt(pred["wkt"]).coords[0])
                )
    return {
        "hidden": len(seen),
        "predicted": sum(map(len, errors.values())),
        "errors": {
            reason: {
                "n": len(v),
                "median_m": round(median(v), 1),
                "p90_m": round(sorted(v)[(9 * len(v) - 1) // 10], 1),
                "over_50m": sum(d > 50 for d in v),
                "over_100m": sum(d > 100 for d in v),
            }
            for reason, v in errors.items()
        },
    }
