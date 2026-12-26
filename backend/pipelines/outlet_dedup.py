"""Group identical register observations for display only, keeping every original ID."""

import re
from collections import defaultdict

from app.services.expansion import fold
from pipelines.location_keys import parse
from pipelines.location_match import meters
from pipelines.outlet_input import Row


def clean(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", fold(s or "")).strip()


def same(a: Row, b: Row) -> bool:
    if not a["ward"] or a["ward"] != b["ward"]:
        return False
    if a["layer"] in ("base", "additional") and b["layer"] in ("base", "additional"):
        return (
            "registration" in a
            and "registration" in b
            and bool(a["registration"])
            and a["registration"] == b["registration"]
            and bool(a["address"])
            and not (a.get("verified") and b.get("verified"))
            and all(a[k] == b[k] for k in ("name", "address", "lon", "lat"))
        )
    if {a.get("specific", a["layer"]), b["layer"]} == {"food", "retail"}:
        return False
    name = clean(a["name"])
    if (
        name != clean(b["name"])
        or len(name) < 5
        or name in {"cafe", "ca phe", "nha hang", "tap hoa", "cua hang", "quan an", "nha thuoc", "quan cafe"}
    ):
        return False
    x, y = clean(a["address"]), clean(b["address"])
    dist = meters((a["lon"], a["lat"]), (b["lon"], b["lat"]))
    if x and y and x != y:
        key = parse(a["address"])
        return bool(key and key == parse(b["address"]) and dist <= 25)
    if x and y and len(x) >= 8 and re.search(r"\b\d+[a-z]?\b", x):
        return dist <= 25
    return dist <= 3 and a["subtype"] == b["subtype"]


def identical_display(a: Row, b: Row) -> bool:
    # Exact repeated map labels only. This gives no evidence of a shared legal identity.
    return (
        a.get("registration") == b.get("registration") == ""
        and a["layer"] == b["layer"] == "base"
        and bool(a["address"])
        and not (a["verified"] and b["verified"])
        and all(a[k] == b[k] for k in ("name", "address", "ward", "lon", "lat"))
    )


def dedup(rows: list[Row]) -> tuple[list[Row], list[tuple[str, str]]]:
    groups: dict[tuple[str, str], list[Row]] = defaultdict(list)
    keep = []
    links = []
    for r in rows:
        group = groups[r["ward"], clean(r["name"])]
        matches = [other for other in group if same(other, r) or identical_display(other, r)]
        if len(matches) == 1:
            main = matches[0]
            if r["layer"] in ("food", "retail"):
                main["specific"] = r["layer"]
                main["specific_label"] = r
            links.append((r["id"], main["id"]))
            main["search"] += " " + r["search"]
        else:
            keep.append(r)
            group.append(r)
    return keep, links
