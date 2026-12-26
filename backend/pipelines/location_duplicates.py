"""Quarantine plausible repeat filings. A shared building alone never identifies a company."""

from collections import defaultdict

from app.services.address_parts import clean, fold
from pipelines.location_keys import name_key
from pipelines.location_match import Site


def siblings(sites: dict[str, Site]) -> dict[str, list[str]]:
    groups: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for sid, site in sites.items():
        addr = fold(site.address)
        if not addr:
            continue
        keys = [("full", fold(site.name), addr), ("reg", site.registration, addr)]
        if site.key and site.district[0]:
            loc = "|".join((*site.key, *site.district))
            keys.extend([("name", name_key(site.name), loc), ("reg", site.registration, loc)])
        for kind, identifier, address in keys:
            if identifier:
                groups[kind, identifier, address].add(sid)
    result: dict[str, set[str]] = defaultdict(set)
    for group in groups.values():
        if len(group) > 1:
            for site_id in group:
                result[site_id].update(group - {site_id})
    return {k: sorted(v) for k, v in result.items()}


def representatives(sites: dict[str, Site], live: set[str], repeated: dict[str, list[str]]) -> set[str]:
    """At most one unmapped row for identical filings; never combine branches, floors or identifiers."""
    allowed = set()
    for sid, others in repeated.items():
        group = {sid, *others}
        if sid != min(group) or live.intersection(group):
            continue
        if any(group != {k, *repeated[k]} for k in group):
            continue
        filings = {(clean(sites[k].name), clean(sites[k].address)) for k in group}
        numbers = {sites[k].registration for k in group if sites[k].registration}
        if len(filings) == 1 and len(numbers) <= 1:
            allowed.add(min(group, key=lambda k: (not sites[k].registration, k)))
    return allowed
