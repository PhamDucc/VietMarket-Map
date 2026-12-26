"""Disjoint accounting of unresolved filings before any proposed match."""


def partition(run):
    counts = dict(mapped=0, review=0, repeat=0, missing=0, searchable=0)
    for sid, site in run.sites.items():
        if sid in run.live or sid in run.new:
            key = "mapped"
        elif sid in run.held:
            key = "review"
        elif sid in run.audit:
            key = "repeat"
        elif not site.address.strip():
            key = "missing"
        else:
            key = "searchable"
        counts[key] += 1
    return counts
