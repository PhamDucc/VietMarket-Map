"""Rebuild a standalone evidence pack for urban Hanoi. No network or vendor dependencies."""

import argparse
import csv
import gzip
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import shapely as sh
from address_reuse import Shared, footprint_number
from company_map import Matcher
from coverage_queue import pending
from footprint_index import Footprints
from guide_entrance import guide, guides
from lane_fit import fit
from lane_graph import Network
from lane_quality import evaluate, supported
from location_checks import OLD
from recover_lane import district_number, guide_only, resolve
from urban_export import BASE, EXTRA, snapshot

GUIDES = "company_guides.jsonl.gz"


def assign(sid, base, extra, loc, graph, region, urban):
    code = loc["ward_code"]
    old = base[sid]["location"] or {}
    point = sh.from_wkt(loc["wkt"])
    if code not in urban or old.get("ward_code") not in (None, code):
        return False
    if not region.contains(point) or graph.geo.ward(point.x, point.y) != code:
        return False
    if sid in extra or old.get("tier") not in (None, "Z", "N", "R"):
        raise ValueError("Overlapping evidence")
    if loc["tier"] == "C":
        base[sid]["location"] = loc
    elif loc["tier"] == "E":
        extra[sid] = {**base[sid], "location": loc}
    else:
        raise ValueError("Unexpected point tier")
    return True


def build(folder, raw, footprints):
    directory, base, extra = snapshot(folder)
    graph = Network(Matcher(raw), raw)
    geo = graph.geo
    city = json.loads((raw / "hn_126_danso_2025.geojson").read_text("utf-8-sig"))
    urban = {
        f["properties"]["ma_xa"]
        for f in city["features"]
        if f["properties"]["ten"].lower().startswith("phường ")
    }
    if not urban:
        raise ValueError("Missing Hanoi wards")
    ward_names = {
        f["properties"]["ma_xa"]: f["properties"]["ten"] for f in city["features"]
    }
    buildings = Footprints(footprints, geo.roads)
    shared = Shared(directory, base, extra)
    nav = []
    changes = []
    logger = Counter()
    examples = {}
    caches = {}
    queue = list(pending(directory, base, extra))
    for row in sorted(queue, key=lambda r: not r["urban_lane"]):
        sid, address = row["site_id"], row["address"]
        item = base[sid]
        previous = item["location"] or {}
        regions = geo.regions(address)
        if row["urban_lane"] and len(regions) > 1:
            if found := district_number(address, graph, regions, ward_names):
                region, loc = found
                if assign(sid, base, extra, loc, graph, region, urban):
                    changes.append((sid, loc, ""))
                    logger["district_number"] += 1
            continue
        if len(regions) != 1 or not row["historic"].startswith("phuong "):
            continue
        rid, region = regions[0]
        if matched := shared.match(address, geo, region):
            loc, source = matched
            loc["historic_id"] = rid
            if assign(sid, base, extra, loc, graph, region, urban):
                changes.append((sid, loc, source))
                logger["shared"] += 1
                continue
        if not row["urban_lane"] or "kiệt" in address.lower():
            loc = footprint_number(address, graph.matcher, buildings, region)
            if loc:
                loc["historic_id"] = rid
                if assign(sid, base, extra, loc, graph, region, urban):
                    changes.append((sid, loc, ""))
                    logger["polygon_number"] += 1
                    continue
        if not row["urban_lane"]:
            continue
        result = resolve(address, graph, region)
        if not result:
            continue
        number, label, guess = result
        route = graph.route(label, region)
        if not route:
            continue
        boundary = OLD.search(address)
        if not boundary:
            continue
        suffix = boundary[0]
        examples[rid, label] = (route, suffix, region)
        logger["restored" if guess else "explicit"] += 1
        code = route.get("ward_code")
        if not guess and not guide_only(address):
            original = fit(graph, route, number, suffix)
        else:
            original = None
        loc = (
            None
            if guide_only(address)
            else original or fit(graph, route, number, suffix, local=True)
        )
        if guess and not loc and not guide_only(address):
            loc = fit(graph, route, number, suffix)
        if (
            loc
            and not guess
            and (original or supported(graph, route, loc, region))
            and assign(sid, base, extra, loc, graph, region, urban)
        ):
            changes.append((sid, loc, ""))
            logger["new_lane"] += 1
            continue
        if code not in urban or previous.get("ward_code") not in (None, code):
            continue
        if (rid, label) not in caches:
            line = sh.from_wkt(route["wkt"])
            area = geo.wards[code]
            caches[rid, label] = (
                buildings.frontages(line, area),
                buildings.partial(label, line, region, area),
            )
        count, partial = caches[rid, label]
        if count:
            logger["near_buildings"] += 1
        if loc and loc["ward_code"] == code:
            xy = sh.from_wkt(loc["wkt"]).coords[0]
            nav.append(
                guide(
                    item,
                    route,
                    "Q",
                    xy,
                    guess,
                    loc["osm_ids"],
                    loc["method"],
                    buildings=count,
                    span=loc.get("span_m"),
                )
            )
        elif (
            not guess
            and not guide_only(address)
            and number in partial
            and number not in graph.houses.get(label, {})
        ):
            oid, x, y = partial[number]
            if geo.ward(x, y) == code:
                nav.append(
                    guide(
                        item,
                        route,
                        "Q",
                        (x, y),
                        False,
                        [oid],
                        "partial_building",
                        buildings=count,
                    )
                )
        nav.extend(guides(graph, item, route, region, guess, count))
    unique = {(x["site_id"], x["tier"]) for x in nav}
    if len(unique) != len(nav) or {x[0] for x in unique} & {r[0] for r in changes}:
        raise ValueError("Duplicate or overlapping guides")
    stats = {
        "input": len(queue),
        "remaining": len(list(pending(directory, base, extra))),
        "new": dict(Counter(loc["reason"] for _, loc, _ in changes)),
        "footprints": len(buildings.polygons),
        "partial": len(buildings.numbers),
        "diagnostics": dict(logger),
        "guide_sites": len({r[0] for r in unique}),
        "guides": {
            tier: {
                "sites": len(records),
                "positions": len({(x["lon"], x["lat"]) for x in records}),
                "recovered": sum(r["recovered"] for r in records),
                "with_buildings": sum(r["footprints"] > 0 for r in records),
            }
            for tier in ("F", "G", "Q")
            if (records := [x for x in nav if x["tier"] == tier])
        },
        "holdout": evaluate(graph, examples.values()),
    }
    return base, extra, nav, changes, stats


def export(folder, raw, footprints, output):
    if output.exists():
        raise FileExistsError(output)
    base, extra, nav, changes, stats = build(folder, raw, footprints)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as root:
        dest = Path(root) / "release"
        dest.mkdir()
        for name, values in (
            (BASE, base.values()),
            (EXTRA, extra.values()),
            (GUIDES, nav),
        ):
            with gzip.open(dest / name, "wt", encoding="utf8") as out:
                for record in values:
                    out.write(
                        json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n"
                    )
        with (dest / "new_points.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.writer(stream)
            writer.writerow(
                ["site_id", "tier", "reason", "source_site_id", "ward", "wkt"]
            )
            for sid, loc, source in changes:
                writer.writerow(
                    [
                        sid,
                        loc["tier"],
                        loc["reason"],
                        source,
                        loc["ward_code"],
                        loc["wkt"],
                    ]
                )
        (dest / "guide_quality.json").write_text(
            json.dumps(stats, indent=2), encoding="utf8"
        )
        dest.rename(output)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "raw", "footprints", "output"):
        parser.add_argument(name, type=Path)
    print(json.dumps(export(**vars(parser.parse_args()))))
