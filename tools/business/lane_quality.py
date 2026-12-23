"""Evaluate genuinely new predictions, without reusing a withheld civic number."""

from collections import defaultdict
from statistics import median

import shapely as sh
from alley_points import canonical
from lane_fit import fit
from location_checks import metric
from place_index import meters


def supported(graph, route, result, region, ignore=None):
    """A third independent local house checks the direction of a junction-only fit."""
    if result["method"] == "alley_number":
        return True
    label = canonical(route["label"])
    numbers = graph.houses.get(label, {})
    line = sh.from_wkt(route["wkt"])
    if line.geom_type != "LineString" or not line.is_simple:
        return False
    path = metric(line)
    point = metric(sh.from_wkt(result["wkt"]))
    t = path.project(point)
    n = int(result["label"].split()[0])
    references = []
    for tag, records in numbers.items():
        if not tag.isdigit() or tag == ignore or len(records) != 1:
            continue
        oid, x, y = records[0]
        if (
            not sh.contains_xy(region, x, y)
            or graph.geo.ward(x, y) != result["ward_code"]
        ):
            continue
        p = metric(sh.Point(x, y))
        if path.distance(p) > 25:
            continue
        position = path.project(p)
        if abs(position - t) <= 100 and abs(int(tag) - n) <= 40:
            references.append((int(tag), position, oid))
    independent = [r for r in references if r[2] not in result["osm_ids"]]
    if not independent:
        return False
    anchors = [
        (k, path.project(metric(sh.Point(a[-2:]))))
        for k, a in graph.branch_anchors(label, route["wkt"]).items()
        if a[0] in result["osm_ids"]
    ]
    anchors.extend((k, pos) for k, pos, oid in references if oid in result["osm_ids"])
    if len(anchors) != 2 or anchors[0][0] == anchors[1][0]:
        return False
    (lo, start), (hi, end) = sorted(anchors)
    return lo < n < hi and all(
        abs(position - (start + (end - start) * (number - lo) / (hi - lo))) <= 25
        for number, position, _ in independent
    )


def evaluate(graph, examples):
    errors = defaultdict(list)
    seen = set()
    for route, suffix, region in examples:
        for no, items in graph.houses.get(canonical(route["label"]), {}).items():
            if len(items) != 1 or not no.isdigit() or items[0][0] in seen:
                continue
            exact = fit(graph, route, no, suffix)
            if not exact or exact["method"] != "alley_number":
                continue
            seen.add(items[0][0])
            result = fit(graph, route, no, suffix, no)
            group = "prior"
            if not result:
                result = fit(graph, route, no, suffix, no, local=True)
                if not result:
                    continue
                group = (
                    "new_supported"
                    if supported(graph, route, result, region, no)
                    else "review_only"
                )
            if items[0][0] in result["osm_ids"]:
                raise ValueError("Target leaked into the holdout anchors")
            errors[group].append(meters(items[0], sh.from_wkt(result["wkt"]).coords[0]))
    return {
        "hidden": len(seen),
        "errors": {
            k: {
                "n": len(v),
                "median_m": round(median(v), 1),
                "p90_m": round(sorted(v)[(9 * len(v) - 1) // 10], 1),
                "max_m": round(max(v), 1),
                "over_50m": sum(d > 50 for d in v),
                "over_100m": sum(d > 100 for d in v),
            }
            for k, v in errors.items()
        },
    }
