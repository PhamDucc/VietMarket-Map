"""Rank public business addresses for a hypothetical batch. No external provider calls."""

import csv
import re
from collections import Counter, defaultdict
from typing import Any

from app.core.datafiles import ready
from app.db.session import query
from app.repositories.company_index import DIRECTORY, REFERENCES
from app.services.address_parts import clean, fold
from app.services.directory_map import overlay
from app.services.location_audit import audit
from app.services.registry import Row, classify, supplement
from pipelines.load.common import DATA_DIR


def group_key(address: str) -> str:
    text = re.sub(r"\s*,\s*", ", ", clean(address)).strip(" ,")
    return re.sub(r",\s*(?:(?:thành phố|tp\.?)\s+)?hà nội(?:,\s*việt nam)?[.]?$", ", hà nội, việt nam", text)


def lane_hints(records: list[Row]) -> None:
    path = ready(DATA_DIR / "exports/hanoi/lane_audit.csv")
    if not path.is_file():
        return
    index = {r["site_id"]: r for r in records}
    with path.open(encoding="utf-8-sig", newline="") as source:
        for hint in csv.DictReader(source):
            row = index.get(hint["site_id"])
            if row and hint.get("review_hint") and group_key(row["address"]) == group_key(hint["address"]):
                row["review_hint"] = hint["review_hint"]


def role(name: str, kind: str) -> str:
    s = fold(f"{name} {kind}")
    for pattern, label in [
        (r"\bchi nhanh\b", "branch"),
        (r"\bvan phong dai dien\b", "representative"),
        (r"\b(cua hang|diem ban|dia diem kinh doanh)\b", "outlet"),
        (r"\btru so chinh\b", "headquarters"),
    ]:
        if re.search(pattern, s):
            return label
    return "registered_address"


def review(
    records: list[Row],
    q: str,
    budget: int,
    limit: int,
    offset: int = 0,
    basis: str | None = None,
    accuracy: str | None = None,
    industry: str = "",
) -> dict[str, Any]:
    locations = audit(records, group_key)
    keys = Counter(
        (r["registration_code"], clean(r["address"]))
        for r in records
        if r["registration_code"] and r["address"]
    )
    known = {
        group_key(r["address"])
        for r in records
        if (r.get("numbered") or r["tier"] in ("V", "A", "B", "C", "I", "E")) and r["address"]
    }
    pending: dict[str, list[Row]] = defaultdict(list)
    matches = []
    bases: Counter[str] = Counter()
    roles: Counter[str] = Counter()
    term = fold(q)
    duplicate = 0
    for r in records:
        address = clean(r["address"])
        r["role"] = role(r["name"], r["kind"] or "")
        r["possible_duplicate"] = keys[(r["registration_code"], address)] > 1
        duplicate += r["possible_duplicate"]
        bases[r["basis"]] += 1
        roles[r["role"]] += 1
        if not r.get("numbered") and r["tier"] not in ("V", "A", "B", "C", "I", "E") and address:
            pending[group_key(address)].append(r)
        if (
            (industry and industry != r.get("industry"))
            or (basis and r["basis"] != basis)
            or (accuracy and r["accuracy"] != accuracy)
        ):
            continue
        if not term or any(
            term in fold(r[k] or "") for k in ("name", "site_id", "registration_code", "address", "industry")
        ):
            matches.append(r)
    groups = []
    for address, group in pending.items():
        urban_lane = bool(re.search(r"\b(ngõ|ngách|hẻm|kiệt)\b", address) and "phường " in address)
        local = address in known
        hints = {r["review_hint"] for r in group if r.get("review_hint")}
        groups.append(
            {
                "address": group[0]["address"],
                "records": len(group),
                "example": group[0]["site_id"],
                "urban_lane": urban_lane,
                "local_match": local,
                "review_hint": next(iter(hints)) if len(hints) == 1 else None,
                "action": "check_saved_evidence" if local else "verify_address",
            }
        )
    groups.sort(
        key=lambda g: (
            not g["urban_lane"],
            not g["local_match"],
            -g["records"],
            not g["review_hint"],
            g["example"],
        )
    )
    plan = [g for g in groups if not g["local_match"]][:budget]
    return {
        "records": len(records),
        "matched": len(matches),
        "companies": matches[offset : offset + limit],
        "industry_sources": dict(bases),
        "location_counts": locations,
        "mapped": len(records) - locations.get("missing", 0),
        "positions": len(
            {
                (r["longitude"], r["latitude"])
                for r in records
                if r.get("longitude") is not None and r.get("latitude") is not None
            }
        ),
        "industries": Counter(r["industry"] for r in records if r.get("industry")).most_common(60),
        "roles": dict(roles),
        "possible_duplicates": duplicate,
        "queue": {
            "total": len(groups),
            "lane_hints": sum(bool(r.get("review_hint")) for r in records),
            "pending": sum(map(len, pending.values())),
            "top": groups[:limit],
            "budget": budget,
            "proposed": plan,
            "impact": sum(g["records"] for g in plan),
            "calls": 0,
            "mode": "simulation",
        },
    }


def directory(
    q: str,
    budget: int,
    limit: int,
    offset: int,
    basis: str | None = None,
    accuracy: str | None = None,
    industry: str = "",
) -> dict[str, Any]:
    records = query(f"""WITH d AS ({DIRECTORY}), refs AS ({REFERENCES})
      SELECT d.site_id,d.name,d.registration_code,d.industry,
      d.kind,d.address,d.tier,d.ward_code,s.source AS url,
      ST_X(d.point_geom) AS longitude, ST_Y(d.point_geom) AS latitude,
      CASE WHEN d.point_geom IS NOT NULL THEN coalesce(ST_Covers(w.geom,d.point_geom),false) END AS inside_ward,
      CASE WHEN d.point_geom IS NOT NULL AND way.geom IS NOT NULL THEN
        round(ST_Distance(d.point_geom::geography, way.geom::geography)::numeric,1)::float8 END AS road_gap_m,
      CASE WHEN d.point_geom IS NULL THEN coalesce(g.tiers,r.tier) END AS guide_tier
      FROM d JOIN company_locations s ON d.site_id=s.site_id
      LEFT JOIN company_map_evidence e ON e.site_id=d.site_id
      LEFT JOIN company_map_extension x ON x.site_id=d.site_id
      LEFT JOIN admin_units w ON w.geo_code=d.ward_code
      LEFT JOIN road_segments way ON way.osm_id=CASE WHEN d.tier='E' THEN x.street_id
        WHEN d.point_geom IS NOT NULL AND d.tier<>'V' THEN e.street_id END
      LEFT JOIN (SELECT site_id,string_agg(tier,'/' ORDER BY tier) AS tiers FROM company_guides
                 GROUP BY site_id) g ON g.site_id=d.site_id
      LEFT JOIN refs r ON r.site_id=d.site_id AND r.geom IS NOT NULL
      WHERE NOT d.shadowed AND d.review<>'rejected' ORDER BY d.site_id""")
    classify(records, supplement())
    overlay(records)
    lane_hints(records)
    return review(records, q, budget, limit, offset, basis, accuracy, industry)
