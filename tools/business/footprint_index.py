"""Associate only numbered buildings and entrances, never infer a number from building order."""

import re
from collections import defaultdict

import shapely as sh
from alley_points import canonical
from location_checks import metric
from place_index import rows


class Footprints:
    def __init__(self, path, roads):
        self.polygons = []
        self.by_id = {}
        self.points = []
        self.numbers = []
        self.road_names = []
        self.road_lines = []
        for oid, number, street, wkt in rows(path):
            poly = sh.from_wkt(wkt)
            if not poly.is_valid or poly.is_empty:
                continue
            if poly.geom_type in ("Polygon", "MultiPolygon"):
                self.polygons.append(poly)
                self.by_id[oid] = poly
            number = re.sub(
                r"^(?:số(?: nhà)?|nhà số)\s*", "", (number or "").strip().lower()
            ).lstrip("0")
            if not street and re.fullmatch(r"[1-9]\d{0,3}[a-z]?", number):
                self.points.append(poly.representative_point())
                self.numbers.append((oid, number, poly))
        self.tree = sh.STRtree(self.polygons)
        self.addresses = sh.STRtree(self.points)
        for key, parts in roads.items():
            for _, line in parts:
                self.road_names.append(canonical(key))
                self.road_lines.append(line)
        self.roads = sh.STRtree(self.road_lines)

    def frontages(self, line, area):
        """Count plausible facades for context, independently of business point evidence."""
        path = metric(line)
        n = 0
        for i in self.tree.query(line, predicate="dwithin", distance=0.00016):
            poly = self.polygons[i]
            if not 12 <= poly.area * 103960 * 110720 <= 2500 or not area.covers(poly):
                continue
            geom = metric(poly)
            if geom.distance(path) <= 15 and not geom.intersects(path):
                n += 1
        return n

    def partial(self, name, line, region, area):
        """One nearby road name with a margin over every other named road. Review only."""
        found = defaultdict(list)
        path = metric(line)
        for i in self.addresses.query(line, predicate="dwithin", distance=0.00020):
            oid, no, poly = self.numbers[i]
            p = self.points[i]
            point = metric(p)
            d = path.distance(point)
            if d > 18 or not region.contains(poly) or not area.contains(poly):
                continue
            if any(
                self.road_names[j] != name
                and metric(self.road_lines[j]).distance(point) <= d + 8
                for j in self.roads.query(p, predicate="dwithin", distance=0.00027)
            ):
                continue
            if poly.geom_type == "Point":
                buildings = [
                    self.polygons[k]
                    for k in self.tree.query(p, predicate="dwithin", distance=0.00002)
                    if metric(self.polygons[k]).distance(point) <= 1.5
                ]
                if (
                    len(buildings) != 1
                    or not region.covers(buildings[0])
                    or not area.covers(buildings[0])
                ):
                    continue
            found[no].append((oid, p.x, p.y))
        return {k: v[0] for k, v in found.items() if len(v) == 1}
