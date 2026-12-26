"""Resolve repeat filings and independent source agreement without verifying any entity."""

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations

from app.services.address_parts import clean
from pipelines.location_keys import parse
from pipelines.location_match import Pin, Site, meters


@dataclass(frozen=True)
class Decision:
    reason: str
    action: str
    target: str
    evidence: list[str]


def canonical(
    sid: str, sites: dict[str, Site], live: set[str], groups: dict[str, list[str]], selected: set[str]
) -> str:
    members = {sid, *groups.get(sid, [])}
    if len(members) < 2 or any({s, *groups.get(s, [])} != members for s in members):
        return ""
    names = {(clean(sites[k].name), clean(sites[k].address)) for k in members}
    registrations = {sites[k].registration for k in members if sites[k].registration}
    if len(names) != 1 or len(registrations) > 1:
        return ""
    leaders = members & (live | selected)
    if len(leaders) != 1 or sid in leaders:
        return ""
    return next(iter(leaders))


def corroborated(site: Site, points: Iterable[Pin]) -> tuple[Pin, list[str]] | None:
    """Use a genuine OSM address near a separate Overture pin, never their centroid."""
    if not site.key:
        return None
    valid = [p for p in points if p.ward and parse(p.address) == site.key]
    if len({p.ward for p in valid}) != 1:
        return None
    houses = [p for p in valid if p.layer in {"osm_house", "osm_alley"}]
    external = [p for p in valid if p.source.startswith("Overture Maps (") and p.score >= 0.8]
    # An alternative pair with lower source confidence is still a conflicting location.
    all_external = [p for p in valid if p.source.startswith("Overture Maps (")]
    pairs = [(a, b) for a in houses for b in all_external if meters(a.xy, b.xy) <= 25]
    if not pairs:
        return None
    support = set(a for a, _ in pairs)
    if any(meters(a.xy, b.xy) > 30 for a, b in combinations(support, 2)):
        return None
    matches = [(a, b) for a, b in pairs if b in external and meters(a.xy, b.xy) >= 0.1]
    if not matches:
        return None
    anchor, _ = min(matches, key=lambda ab: (meters(ab[0].xy, ab[1].xy), -ab[1].score, ab[0].rid, ab[1].rid))
    if any(meters(anchor.xy, b.xy) > 30 for _, b in pairs):
        return None
    return anchor, sorted({p.rid for pair in pairs for p in pair})
