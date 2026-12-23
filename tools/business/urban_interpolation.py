"""Bounded, opt-in street interpolation between same-parity OSM observations."""

import math
from string import ascii_lowercase

import shapely as sh
from company_map import observation
from location_checks import LANE, metric
from place_index import meters, one_site


def neighbor(numbers, junctions, n, road, sign):
    for gap in range(2, 41, 2):
        key = str(n + sign * gap), road
        houses = numbers.get(key)
        mouth = junctions.get(key)
        if not houses and not mouth:
            continue
        point = one_site(houses) if houses else mouth
        if not point or (mouth and meters(point, mouth) > 40):
            return None
        return gap, point, houses
    return None


def follows_road(tree, line):
    """Check the chord between road projections independently of building setbacks."""
    ends = []
    for xy in metric(line).coords:
        p = sh.Point(xy)
        segment = tree.geometries[tree.nearest(p)]
        ends.append(segment.interpolate(segment.project(p)))
    chord = sh.LineString(ends)
    if chord.length < 3:
        return False
    steps = max(2, math.ceil(chord.length / 8))
    tolerance = min(10, max(4, chord.length * 0.07))
    for i in range(1, steps):
        sample = chord.interpolate(i / steps, normalized=True)
        if sample.distance(tree.geometries[tree.nearest(sample)]) > tolerance:
            return False
    return True


def estimate(geo, numbers, junctions, key, region):
    """No extrapolation, no odd/even mixing and no substitution for mapped numbers."""
    no, road = key
    if (
        not no.isdigit()
        or not 2 < int(no) < 2000
        or LANE.search(road)
        or road not in geo.roads
        or key in numbers
        or key in junctions
    ):
        return None
    n = int(no)
    left = neighbor(numbers, junctions, n, road, -1)
    right = neighbor(numbers, junctions, n, road, 1)
    if not left or not right:
        return None
    a, u, low = left
    b, v, high = right
    span = meters(u, v)
    if (
        u[0] == v[0]
        or a + b > 48
        or not 3 <= span <= 200
        or not 1 <= span / (a + b) <= 16
    ):
        return None
    if any(
        (str(num) + suffix, road) in numbers
        for num in range(n - a + 2, n + b, 2)
        for suffix in ascii_lowercase
    ):
        return None
    # A reversal or a jump just outside the bracket can indicate two numbering schemes.
    for sign, anchor, opposite, gap in ((-1, u, v, a), (1, v, u, b)):
        for step in range(2, 11, 2):
            k = (str(n + sign * (gap + step)), road)
            neighbors = numbers.get(k)
            adjacent = one_site(neighbors) if neighbors else junctions.get(k)
            if adjacent is None:
                continue
            if sh.contains_xy(region, *adjacent[-2:]) and (
                meters(anchor, adjacent) > 45 + step * 16
                or meters(adjacent, opposite) + 20 < span
            ):
                return None
            break
    xy = tuple(
        round((x * b + y * a) / (a + b), 7) for x, y in zip(u[-2:], v[-2:], strict=True)
    )
    code = geo.ward(*xy)
    line = sh.LineString([u[-2:], v[-2:]])
    if not follows_road(geo.road_tree(road), line):
        return None
    if not code or not region.contains(line) or not geo.wards[code].contains(line):
        return None
    for witness in (low or [u]) + (high or [v]):
        if (
            geo.ward(*witness[-2:]) != code
            or not sh.contains_xy(region, *witness[-2:])
            or geo.nearest(road, witness[-2:])[0] > 40
        ):
            return None
    distance, way = geo.nearest(road, xy)
    if not way or distance > 30 or not sh.contains_xy(region, *xy):
        return None
    steps = max(2, math.ceil(span / 10))
    if any(
        geo.nearest(road, line.interpolate(i / steps, normalized=True).coords[0])[0]
        > 35
        for i in range(1, steps)
    ):
        return None
    reason = "noi_suy_pho_cung_chan_le"
    if not low or not high:
        reason += "_co_moc_ngo"
    return observation(
        "E",
        "extended_interpolation",
        f"{no} {road}",
        [u[0], v[0]],
        sh.Point(xy),
        code,
        reason,
        street_id=way,
        distance_m=round(distance, 1),
        span_m=round(span, 1),
    )
