"""Partition candidate sites into non-overlapping new, refinement and review groups."""

import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from app.services.address_parts import fold
from app.services.company_aliases import brand_match
from pipelines.enrich_directory import LABELS, enrich
from pipelines.location_alleys import lane_ref, osm_addresses, routes, slash
from pipelines.location_buildings import building_keys, buildings
from pipelines.location_corridors import Corridors, bracket
from pipelines.location_duplicates import representatives, siblings
from pipelines.location_keys import Address, parse
from pipelines.location_match import Geography, Pin, Site, meters, snapshot
from pipelines.location_nearby import fallback
from pipelines.location_pois import catalogue
from pipelines.location_review import Decision, canonical, corroborated
from pipelines.location_sources import index_pins

ADDRESS_TIERS = "VABCIE"
GUIDES = "FGQNZLT"
METHODS = {
    **LABELS,
    "shared": "Cùng số và đường với mốc danh bạ, chưa xác nhận doanh nghiệp",
    "unit": "Khớp địa chỉ sau chuẩn hóa thông tin tầng/phòng, chưa duyệt",
    "nearby": "Số nhà gần cùng chẵn/lẻ, không phải tọa độ trụ sở",
    "junction": "Điểm giao ngõ và đường chính OSM, không phải số nhà",
    "village": "Mốc thôn/làng trùng tên và địa giới, không phải trụ sở",
    "corridor": "Mốc đoạn đường trong địa bàn, không phải số nhà",
    "bracket": "Nội suy giữa hai số cùng bên cách nhau tối đa 90 m, chưa xác minh",
    "consensus": "Mốc số nhà OSM có điểm Overture gần, chưa xác minh",
    "address": "Cùng địa chỉ, chưa xác nhận pháp nhân",
    "brand": "Địa chỉ và tên phù hợp",
    "building": "Mốc tòa nhà",
    "slash": "Địa chỉ có dấu gạch chéo",
    "interpolation": "Nội suy cùng bên ngõ",
    "lane": "Mốc ngõ ngắn, không phải số nhà",
}


@dataclass(frozen=True)
class Match:
    pin: Pin
    method: str
    score: float
    evidence: tuple[str, ...]


@dataclass
class Run:
    sites: dict[str, Site]
    live: dict[str, dict[str, str]]
    geo: Geography
    inputs: dict[str, int]
    new: dict[str, Match] = field(default_factory=dict)
    upgrades: dict[str, Match] = field(default_factory=dict)
    held: dict[str, tuple[str, list[str]]] = field(default_factory=dict)
    reasons: Counter[str] = field(default_factory=Counter)
    audit: dict[str, Decision] = field(default_factory=dict)
    preferred: dict[str, Match] = field(default_factory=dict)
    checks: dict = field(default_factory=dict)
    original: dict = field(default_factory=dict)
    before: dict = field(default_factory=dict)


def conflict(points: list[Pin]) -> bool:
    return len({p.ward for p in points}) > 1 or any(
        meters(a.xy, b.xy) > 30 for i, a in enumerate(points) for b in points[i + 1 :]
    )


def rank(site: Site, points: list[Pin], method: str) -> Match:
    def same(p: Pin) -> bool:
        return (
            method == "address" and p.layer not in ("address", "osm_alley") and brand_match(site.name, p.name)
        )

    p = max(points, key=lambda x: (same(x), x.score, x.layer == "business", x.rid))
    if same(p):
        method = "brand"
    score = min(
        p.score,
        {"lane": 0.5, "interpolation": 0.6, "slash": 0.69, "building": 0.75, "address": 0.9, "brand": 0.98}[
            method
        ],
    )
    if method in {"address", "brand"} and re.search(
        r"\b(tang|lau|phong|toa nha|can ho|chung cu|van phong)\b", fold(site.address)
    ):
        score = min(score, 0.79)
    return Match(p, method, round(score, 4), tuple(sorted({x.rid for x in points})))


def baseline(r: dict[str, str]) -> Pin:
    return Pin(
        r["site_id"],
        "base",
        r["ten"],
        r["dia_chi"],
        r["ma_xa"],
        (float(r["kinh_do"]), float(r["vi_do"])),
        0.0,
        r["nguon"],
        "",
    )


def building_conflict(site: Site, p: Pin) -> bool:
    """Do not use a tower name to override a conflicting entrance or street."""
    if not p.address:
        return site.key is not None
    key = parse(p.address)
    if site.key and key:
        return site.key != key
    source = fold(p.address)
    original = fold(site.address)
    if key:
        if not re.search(rf"\b{re.escape(key.street)}\b", original):
            return True
        for prefix, value in (("ngo", key.alley), ("ngach", key.sub)):
            labels = re.findall(rf"\b{prefix} (\d+[a-z]?)\b", original)
            if {v.lstrip("0") for v in labels} != ({value.lstrip("0")} if value else set()):
                return True
        numbers = re.findall(r"\bso (?:nha )?(\d+[a-z]?)\b", original)
        entrance = (
            r"ngach" if key.sub else r"ngo" if key.alley else rf"(?:(?:pho|duong) )?{re.escape(key.street)}"
        )
        numbers.extend(re.findall(rf"\b(\d+[a-z]?) +{entrance}\b", original))
        return any(n.lstrip("0") != key.house for n in numbers)
    if re.match(r"^(?:ngo|ngach) \d", source):
        return not re.search(rf"\b{re.escape(source)}\b", original)
    street = re.sub(r"^(?:pho|duong) ", "", source)
    return len(street) < 3 or not re.search(rf"\b{re.escape(street)}\b", original)


def reconcile(
    root: Path,
    display: Path | None,
    db: sqlite3.Connection,
    *,
    registry: tuple[dict[str, Site], dict[str, dict[str, str]]] | None = None,
) -> Run:
    raw = root / "raw"
    if registry is not None:
        sites, live = registry
    elif display is not None:
        sites, live = snapshot(root / "exports/hanoi/danh_ba_tong_hop.csv", display)
    else:
        raise ValueError("Missing registry")
    geo = Geography(raw, sites)
    records, inputs = catalogue(db)
    run = Run(sites, live, geo, inputs)
    repeated = siblings(sites)
    selected = representatives(sites, set(live), repeated)
    aliases = buildings(records, raw, geo)
    roads = routes(raw)
    corridors = Corridors(raw, geo, roads)
    locality_counts: Counter[str] = Counter()
    addr = osm_addresses(raw, geo)
    inputs.update(Counter(p.layer for p in addr))
    index = index_pins([*records, *addr])
    anchors = index_pins(p for p in addr if p.layer == "osm_alley")
    old_index: dict[tuple[Address, tuple[str, str]], list[Pin]] = defaultdict(list)
    for sid, r in live.items():
        site = sites[sid]
        pin = baseline(r)
        if (
            geo.ward(pin.xy) != pin.ward
            or r["lop"] not in set(ADDRESS_TIERS + GUIDES)
            or (r["lop"] == "V") != (r["da_duyet"] == "Có")
        ):
            raise ValueError(f"Invalid display point {sid}")
        if site.key and r["lop"] in ADDRESS_TIERS:
            old_index[site.key, site.district].append(pin)
    for sid, site in sorted(sites.items()):
        existing = sid in live
        if existing and live[sid]["lop"] in ADDRESS_TIERS:
            continue
        if not site.address:
            run.reasons["missing_address"] += 1
            continue
        if sid in repeated and sid not in selected:
            run.held[sid] = ("duplicate", repeated[sid])
            continue
        keys = [site.key] if site.key else slash(site.address)
        hits = {k: pts for k in keys if (pts := [p for p in index.get(k, []) if geo.accepts(site, p)])}
        if len(hits) > 1:
            run.held[sid] = ("ambiguous_slash", [p.rid for group in hits.values() for p in group])
            continue
        method = "address" if site.key else "slash"
        points = next(iter(hits.values()), [])
        if method == "slash" and points and not any(p.layer == "osm_alley" for p in points):
            run.held[sid] = ("slash_without_anchor", [p.rid for p in points])
            continue
        matched_building = [
            p
            for key in sorted(building_keys(site.address))
            for p in aliases.get(key, [])
            if geo.accepts(site, p)
        ]
        if points and matched_building and conflict(points + matched_building):
            run.held[sid] = ("building_conflict", [p.rid for p in points + matched_building])
            continue
        if not points and matched_building:
            if any(building_conflict(site, p) for p in matched_building):
                run.held[sid] = ("building_address", [p.rid for p in matched_building])
                continue
            points = matched_building
            method = "building"
        if not points:
            ref = lane_ref(site, geo, roads, anchors)
            if ref and (not existing or ref.layer == "interpolation"):
                points = [ref]
                method = ref.layer
        if not points:
            if not existing and site.key and not old_index.get((site.key, site.district)):
                marker = bracket(site, geo, index, corridors) or corridors.match(site)
                if marker:
                    run.new[sid] = Match(marker, marker.layer, marker.score, (marker.rid,))
                    continue
            if not existing and not site.key:
                place = corridors.village(site)
                if place and locality_counts[place.ward] < 5:
                    locality_counts[place.ward] += 1
                    run.new[sid] = Match(place, place.layer, place.score, (place.rid,))
                    continue
            if not existing and site.district[0].startswith("phuong "):
                hint = fallback(site, index, corridors, old_index, live)
                if hint:
                    run.new[sid] = Match(hint, hint.layer, hint.score, (hint.rid,))
                    continue
            run.reasons["no_match"] += 1
            continue
        if conflict(points):
            run.held[sid] = ("multiple_positions", [p.rid for p in points])
            continue
        key = next(iter(hits), site.key)
        related = old_index.get((key, site.district), []) if key else []
        if related and conflict(points + related):
            run.held[sid] = ("prior_conflict", [p.rid for p in points + related])
            continue
        match = rank(site, points, method)
        if geo.ward(match.pin.xy) != match.pin.ward or not 0 < match.score <= 1:
            raise ValueError(f"Unsafe match {sid}")
        if existing and live[sid]["ma_xa"] != match.pin.ward:
            run.held[sid] = ("guide_ward", [match.pin.rid])
            continue
        (run.upgrades if existing else run.new)[sid] = match
    # Revisit only previously held, unmapped sites. The first pass stays intact for comparison.
    all_pins = {p.rid: p for p in [*records, *addr]}
    if len(all_pins) != len(records) + len(addr):
        raise ValueError("Ambiguous source IDs")
    live_ids = set(live)
    for sid, (reason, evidence) in list(run.held.items()):
        if sid in live_ids:
            continue
        site = sites[sid]
        action, target = "review", ""
        if reason == "duplicate":
            target = canonical(sid, sites, live_ids, repeated, selected)
            if target:
                action = "repeat"
        elif reason == "multiple_positions" and site.key:
            points = [all_pins[i] for i in evidence if i in all_pins]
            if len(points) == len(evidence) and all(geo.accepts(site, p) for p in points):
                found = corroborated(site, points)
                if found:
                    anchor, support = found
                    previous = old_index.get((site.key, site.district), [])
                    if not conflict([anchor, *previous]):
                        action, target = "proposed", anchor.rid
                        run.new[sid] = Match(anchor, "consensus", 0.76, tuple(support))
        run.audit[sid] = Decision(reason, action, target, evidence)
        if action != "review":
            del run.held[sid]
    enrich(run, corridors, raw, index)
    return run
