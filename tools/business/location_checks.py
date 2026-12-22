"""Spatial checks shared by the offline company map builder. WGS84 in and out."""

import json
import re
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

import shapely as sh
from place_index import meters, rows
from shapely import Point, affinity
from shapely.geometry import shape
from toa_do import flat
from vn_address import street_key

OLD = re.compile(r"(?:^|,)\s*((?:phường|xã|thị trấn)\s+[^,]+),\s*(?:quận|huyện|thị xã)\s+[^,]+", re.I)
CURRENT = re.compile(r"(?:^|,)\s*((?:phường|xã)\s+[^,]+),\s*(?:thành phố|tp\.?)\s+hà", re.I)
LANE = re.compile(r"\b(?:ngõ|ngách|hẻm|kiệt)\b", re.I)


def metric(geometry):
    # Local linear approximation around 21 degrees north, only for short distances.
    return affinity.scale(geometry, xfact=103960, yfact=110720, origin=(0, 0))


def read_json(path):
    return json.loads(path.read_text("utf-8-sig"))


def historic_name(address):
    m = OLD.search(address)
    return flat(m[1]) if m else ""


class Geography:
    def __init__(self, raw):
        self.history = defaultdict(list)
        for name, rid, wkt in read_json(raw / "hanoi_historic_wards.json"):
            poly = sh.from_wkt(wkt)
            sh.prepare(poly)
            self.history[name].append((rid, poly))
        self.wards = {}
        self.by_name = defaultdict(list)
        for feature in read_json(raw / "hn_126_danso_2025.geojson")["features"]:
            prop = feature["properties"]
            geom = shape(feature["geometry"])
            self.wards[prop["ma_xa"]] = geom
            self.by_name[flat(prop["ten"])].append((prop["ma_xa"], geom))
        self.codes = list(self.wards)
        self.tree = sh.STRtree(list(self.wards.values()))
        self.roads = defaultdict(list)
        for way, name, *_, wkt in rows(raw / "hanoi_roads.jsonl.gz"):
            if name and (key := street_key(name)):
                self.roads[key].append((way, sh.from_wkt(wkt)))

    @lru_cache(maxsize=50000)
    def ward(self, x, y):
        ids = self.tree.query(Point(x, y), predicate="within")
        return self.codes[ids[0]] if len(ids) == 1 else None

    def regions(self, address):
        if old := historic_name(address):
            return self.history.get(old, [])
        if match := CURRENT.search(address):
            return self.by_name.get(flat(match[1]), [])
        return []

    @lru_cache(maxsize=8000)
    def road_tree(self, key):
        return sh.STRtree([metric(line) for _, line in self.roads[key]])

    def nearest(self, key, xy):
        if key not in self.roads:
            return None, None
        p = metric(Point(xy))
        tree = self.road_tree(key)
        idx = tree.nearest(p)
        return p.distance(tree.geometries[idx]), self.roads[key][idx][0]


def explicit_number(address, key):
    """Check a number embedded in a building label, never an entrance, floor or range."""
    if not key:
        return False
    no, street = key
    if LANE.search(address) and not LANE.search(street):
        return False
    text = street_key("x " + address)
    m = re.search(
        r"(?<![\w/.-])" + re.escape(no) + r"\s+(?:(?:đường phố|đường|phố|đ)\s+)?" + re.escape(street) + r"$",
        text,
    )
    if not m or re.search(
        r"(?:ngõ|ngách|hẻm|tầng|phòng|căn|lô|mã|ki ốt|tổ|đội|km)\s*(?:số)?$", text[: m.start()].strip()
    ):
        return False
    return not re.search(r"\d\s*[-–+]\s*" + re.escape(no) + r"\b", address, re.I)


def compact(options, region, geo, code):
    return (
        len(options) <= 12
        and all(geo.ward(*o[-2:]) == code and sh.contains_xy(region, *o[-2:]) for o in options)
        and all(meters(a, b) <= 25 for a, b in combinations(options, 2))
    )


def grade(*, state, exact, clustered, distance, conflict, same_street, previous, ambiguous=False):
    issues = []
    if ambiguous:
        issues.append("dia_chi_hoac_ranh_mo_ho")
    if state != "trong_ranh":
        issues.append(state)
    if not exact:
        issues.append("thieu_khop_so_nha_duong")
    if not clustered:
        issues.append("cum_diem_can_kiem_tra")
    if distance is None:
        issues.append("thieu_tuyen")
    elif distance > 60:
        issues.append("xa_tuyen")
    if previous:
        issues.append("xem_lai_doi_chieu_cu")
    if conflict:
        issues.append("xung_dot_toa_nha")
    if not issues:
        return "A", "khop_so_duong_gan_tuyen_hai_ranh"
    reference = same_street and distance is not None and distance <= 100 and state == "trong_ranh"
    unsafe = (
        ambiguous
        or state == "lech_ranh"
        or not clustered
        or conflict
        or previous
        or (distance is not None and distance > 150)
        or not (exact or reference)
    )
    return ("C" if unsafe else "B"), "|".join(issues)
