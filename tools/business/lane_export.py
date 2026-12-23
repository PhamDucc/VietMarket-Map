"""Audited offline rerun. Both input layers remain intact on every run."""

import argparse
import csv
import gzip
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import shapely as sh
from company_map import Matcher
from coverage_queue import pending, profile
from lane_address import compressed, lane_key
from lane_fit import fit, holdout
from lane_graph import Network, chain
from location_checks import OLD
from urban_buildings import building_reference
from urban_export import BASE, EXTRA, snapshot


def enrich(directory, base, extra, graph, urban):
    rows = list(pending(directory, base, extra))
    stats = {
        "before": profile(rows),
        "priority": profile([r for r in rows if r["urban_lane"]]),
    }
    examples = {}
    addresses = {}
    for row in sorted(rows, key=lambda r: not r["urban_lane"]):
        sid, address = row["site_id"], row["address"]
        row.update(path="", matched="", review_hint="", result="", reason="")
        if not row["historic"].startswith("phuong "):
            continue
        item = base[sid]
        old = item["location"] or {}
        regions = graph.geo.regions(address)
        if len(regions) != 1:
            continue
        rid, region = regions[0]
        if row["urban_lane"]:
            key = lane_key(address)
            if not key:
                if parts := compressed(address):
                    row["review_hint"] = graph.hint(parts, region) or ""
                continue
            number, label = key
            row["path"] = " > ".join(chain(label))
            route = graph.route(label, region)
            if not route:
                continue
            row["matched"] = route["label"]
            boundary = OLD.search(address)
            if not boundary:
                continue
            suffix = boundary[0]
            examples[(rid, label)] = (route, suffix)
            loc = fit(graph, route, number, suffix)
        else:
            loc = building_reference(graph.matcher, address, region)
        if not loc:
            continue
        code = loc["ward_code"]
        if code not in urban or old.get("ward_code") not in (None, code):
            continue
        point = sh.from_wkt(loc["wkt"])
        if not region.contains(point) or graph.geo.ward(point.x, point.y) != code:
            raise ValueError("Conflicting geography")
        if addresses.setdefault(address.casefold(), loc["wkt"]) != loc["wkt"]:
            raise ValueError("Ambiguous normalized address")
        loc["historic_id"] = rid
        row.update(result=loc["tier"], reason=loc["reason"])
        if loc["tier"] == "E":
            extra[sid] = {**item, "location": loc}
        elif loc["tier"] == "C":
            item["location"] = loc
        else:
            raise ValueError("Unexpected tier")
    stats.update(
        parsed=sum(bool(r["path"]) for r in rows),
        linked=sum(bool(r["matched"]) for r in rows),
        hints=sum(bool(r["review_hint"]) for r in rows),
        added=dict(Counter(r["reason"] for r in rows if r["result"])),
        after=profile(list(pending(directory, base, extra))),
        holdout=holdout(graph, examples.values()),
    )
    return rows, stats


def export(folder, raw, output):
    if output.exists():
        raise ValueError("Choose a new empty destination path")
    directory, base, extra = snapshot(folder)
    features = json.loads((raw / "hn_126_danso_2025.geojson").read_text("utf-8-sig"))[
        "features"
    ]
    urban = {
        f["properties"]["ma_xa"]
        for f in features
        if f["properties"]["ten"].lower().startswith("phường ")
    }
    if not urban:
        raise ValueError("Missing urban boundaries")
    rows, stats = enrich(directory, base, extra, Network(Matcher(raw), raw), urban)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as root:
        dest = Path(root) / "snapshot"
        dest.mkdir()
        for name, layer in [(BASE, base), (EXTRA, extra)]:
            with gzip.open(dest / name, "wt", encoding="utf8") as stream:
                for item in layer.values():
                    stream.write(
                        json.dumps(item, ensure_ascii=False, allow_nan=False) + "\n"
                    )
        with (dest / "lane_audit.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            if rows:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                for row in rows:
                    writer.writerow(
                        {
                            k: "'" + v
                            if isinstance(v, str)
                            and v.lstrip().startswith(("=", "@", "+", "-"))
                            else v
                            for k, v in row.items()
                        }
                    )
        (dest / "lane_quality.json").write_text(
            json.dumps(stats, indent=2), encoding="utf8"
        )
        dest.rename(output)
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("folder", "raw", "output"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    print(json.dumps(export(**vars(args))))
