"""Exploratory location score. No population imputation, no held chain points."""


def _enough(c):
    return bool(c["near"]) and c["area"] >= 15625


def _limits(cells):
    valid = [c for c in cells if _enough(c)]
    return max((c["near"] for c in valid), default=1), max(1, max((c["other"] for c in valid), default=1))


def _score(c, high, most):
    return round(100 * (0.6 * c["near"] / high + 0.4 * (1 - c["other"] / most)), 1)


def with_parts(cells):
    """Thêm số điểm từng phần đóng góp vào điểm của ô; cộng lại đúng bằng điểm. Cần đủ mọi ô để biết mức lớn nhất."""
    high, most = _limits(cells)
    out = []
    for c in cells:
        parts = []
        if _enough(c):
            anchors = round(60 * c["near"] / high, 1)
            rest = round(_score(c, high, most) - anchors, 1)
            parts = [
                {"label": "hút khách", "points": anchors, "max": 60},
                {"label": "ít cạnh tranh", "points": rest, "max": 40},
            ]
        out.append({**c, "parts": parts})
    return out


def score(cells):
    high, most = _limits(cells)
    for c in cells:
        c["score"] = _score(c, high, most) if _enough(c) else None
    return sorted(cells, key=lambda c: (c["score"] is None, -(c["score"] or 0), c["id"]))
