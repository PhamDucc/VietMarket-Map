from pipelines.address_variants import normalized
from pipelines.local_access import access
from pipelines.location_match import meters
from pipelines.spatial_evidence import tight


def resolve(site, roads, evidence, old=None):
    key = normalized(site.address)
    if key and not key.sub:
        hits = evidence.local(site, evidence.numbers.get(key, []))
        if hits:
            chosen = tight(hits, 25)
            if not chosen:
                return None
            if old and (chosen.ward != old.ward or meters(chosen.xy, old.xy) > 100):
                return None
            return "precise", chosen, hits
    if old:
        return None
    return evidence.landmark(site) or access(site, roads, evidence, key)
