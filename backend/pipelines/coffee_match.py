"""Prefer OSM as reference. Never use proximity alone to merge outlets."""

import re
from collections import defaultdict

from pipelines.coffee_input import Row
from pipelines.location_match import meters


def brand(key: str) -> str:
    return " ".join(re.sub(r"\b(?:ca phe|caphe|cafe|coffee|quan|shop)\b", " ", key).split())


def reconcile(points: list[Row]):
    index: dict[str, list[Row]] = defaultdict(list)
    aliases = []
    uncertain = []
    if len({p["id"] for p in points}) != len(points):
        raise ValueError("Repeated source identifier")
    names: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for p in points:
        names[p["ward"], brand(p["key"])].append(p)
    for p in points:
        group = index[p["ward"]]
        near = [
            r
            for r in group
            if abs(r["x"] - p["x"]) < 0.0005 and meters((r["x"], r["y"]), (p["x"], p["y"])) <= 35
        ]
        exact = [
            r
            for r in near
            if len(p["key"]) >= 5
            and brand(p["key"]) == brand(r["key"])
            and len(brand(p["key"])) >= 5
            and not brand(p["key"]).isdigit()
            and brand(p["key"]) not in {"tra sua", "giai khat", "sinh to", "nha hang"}
            and p["source"] != r["source"]
            and p["key"]
            not in {
                "ca phe",
                "coffee",
                "cafe sua",
                "quan ca phe",
                "coffee shop",
                "quan cafe",
                "tiem ca phe",
                "tra sua",
                "ca phe sua",
                "cafe coffee",
            }
            and meters((r["x"], r["y"]), (p["x"], p["y"])) <= (20 if p["key"] == r["key"] else 15)
        ]
        if len(exact) == 1 and all(
            q["id"] in (p["id"], exact[0]["id"])
            or meters((q["x"], q["y"]), (exact[0]["x"], exact[0]["y"])) > 35
            for q in names[p["ward"], brand(p["key"])]
        ):
            aliases.append([p["id"], exact[0]["id"]])
            continue
        if near:
            uncertain.append(p["id"])
        group.append(p)
    return index, aliases, uncertain
