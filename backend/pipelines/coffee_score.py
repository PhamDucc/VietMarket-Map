"""Exploratory location score. No population imputation, no held chain points."""


def score(cells):
    valid = [c for c in cells if c["near"] and c["area"] >= 15625]
    high = max((c["near"] for c in valid), default=1)
    most = max(1, max((c["other"] for c in valid), default=1))
    for c in cells:
        c["score"] = (
            round(100 * (0.6 * c["near"] / high + 0.4 * (1 - c["other"] / most)), 1)
            if c["area"] >= 15625 and c["near"]
            else None
        )
    return sorted(cells, key=lambda c: (c["score"] is None, -(c["score"] or 0), c["id"]))
