"""Validate a local bracket independently of total lane length, with no extrapolation."""


def consistent(observations, branches, lo, n, hi):
    if not lo < n < hi or hi - lo > 32:
        return False
    _, left = observations[lo]
    _, right = observations[hi]
    span = abs(right - left)
    both = lo in branches and hi in branches
    if not 4 <= span <= (85 if both else 100) or not 1.0 <= span / (hi - lo) <= 10:
        return False
    forward = 1 if right > left else -1
    corroborated = False
    for k, (_, pos) in observations.items():
        if k in (lo, hi):
            continue
        projected = (pos - left) * forward
        if (k < lo and projected > 8) or (k > hi and projected < span - 8):
            return False
        if lo < k < hi and abs(projected - span * (k - lo) / (hi - lo)) > max(
            10, span * 0.3
        ):
            return False
        if (
            abs(projected - span * (k - lo) / (hi - lo)) <= max(12, span * 0.35)
            and -80 <= projected <= span + 80
        ):
            corroborated = True
    return corroborated or span <= (55 if both else 65)
