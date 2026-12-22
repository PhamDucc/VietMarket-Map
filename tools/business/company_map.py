"""Build one map observation per directory row, entirely from local OSM files."""

import argparse
import csv
import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import shapely as sh
from location_checks import (
    LANE,
    Geography,
    compact,
    explicit_number,
    grade,
    historic_name,
    metric,
)
from place_index import building, identifiers, meters, one_site, reference, rows
from shapely import Point
from toa_do import normal
from vn_address import address_keys, street_key

CREDIT = "© OpenStreetMap contributors, ODbL 1.0 · https://www.openstreetmap.org/copyright"
UNSAFE = re.compile(r";|\b(?:đối diện|bên cạnh|gần|phía sau|cách số|ngã tư|ngã ba|và số)\b", re.I)
END = re.compile(r",\s*(?:phường|xã(?! đàn)|thị trấn|quận|huyện|thành phố|tp\.)\s+", re.I)
SECTOR = re.compile(
    r"\b(thôn|làng|xóm|khu đô thị|kđt|kcn|ccn|cụm công nghiệp|khu công nghiệp)\s+([^,;]+)", re.I
)


def before_ward(address):
    return normal(END.split(address, 1)[0]).lower()


def unsafe_address(text):
    # Unit codes like "Lô HH 2-2" and "14-15A, Tầng 7" are not civic ranges.
    for part in text.split(","):
        if re.search(r"\b\d+[a-z]?\s*[-–+]\s*\d", part):
            if re.match(r"^\s*(?:phòng|tầng|lô|căn)\b", part) and not re.search(
                r"\b(?:số|phố|đường)\b", part
            ):
                continue
            if re.fullmatch(r"\s*\d+-\d+[a-z]?\s*", part) and re.search(r"\btầng\b.*\bsố\s+\d", text):
                continue
            return True
    return bool(UNSAFE.search(text))


def number_keys(address):
    text = before_ward(address)
    if unsafe_address(text) or len(re.findall(r"\bsố(?: nhà)?\s*\d", text)) > 1:
        return []
    keys = address_keys(re.sub(r"^nhà\s+số\s+", "Số ", address, flags=re.I))
    if keys:
        return keys
    if LANE.search(text) or re.search(r"\b(thôn|xóm|tổ|lô|km)\b", text):
        return []
    # Retry the civic portion only when there is a single explicit number after a unit label.
    m = re.search(r"\bsố(?: nhà)?\s*\d", text)
    if m and re.search(r"\b(tầng|phòng|toà|tòa|tháp|căn|văn phòng|chung cư)\b", text[: m.start()]):
        if not re.search(r"\d+[a-z]?\s+(?:phố|đường)\b", text[: m.start()]):
            return address_keys(text[m.start() :])
    return []


def road_keys(address, keys):
    """Prefer the most specific lane. A parent road is labelled as such, never a site pin."""
    text = before_ward(address)
    if ";" in text or " và số " in text:
        return []
    labels = [s for _, s in keys]
    text = re.sub(r"\b(ngõ|ngách|hẻm)\s*(\d+[a-z]?(?:/\d+)*)\s*,\s*", r"\1 \2 ", text)
    if m := re.search(r"\b(ngõ|ngách|hẻm)\s*([^,]+)", text):
        lane = street_key(m[1] + " " + m[2])
        labels = [s for s in labels if LANE.search(s)]
        labels.append(lane)
        if main := re.search(r"\bngõ\s*\d+[a-z]?(?:/\d+)*\s+(.+)", lane):
            labels.append(street_key(main[0]))
            labels.append(street_key(main[1]))
    if match := re.search(r"(?:^|,|\s)(?:đường|phố|đ\.)\s+([^,]+)", text):
        labels.append(street_key(match[1]))
    return list(dict.fromkeys(s for s in labels if len(s) >= 3 and not s.isdigit()))


def observation(tier, method, label, osm_ids, geom, code, reason, **extra):
    return dict(
        tier=tier,
        method=method,
        label=label,
        osm_ids=sorted(set(osm_ids)),
        ward_code=code,
        wkt=geom.wkt,
        reason=reason,
        attribution=CREDIT,
        **extra,
    )


def sector_key(name):
    name = street_key(name)
    return re.sub(r"^(?:thôn|làng|xóm|khu đô thị|kđt|kcn|ccn|cụm công nghiệp|khu công nghiệp)\s+", "", name)


def number_landmark(numbers, key, region, geo):
    """A nearby *number* is a reference only. Never assign it as the business address."""
    number, street = key
    if key in numbers or not (m := re.fullmatch(r"([1-9]\d{0,3})([a-z]?)", number)):
        return None
    n = int(m[1])
    candidates = [n] if m[2] else [n - 2, n + 2]
    values = [v for num in candidates for v in numbers.get((str(num), street), [])]
    hit = one_site(values)
    if not hit or not all(sh.contains_xy(region, *v[-2:]) for v in values):
        return None
    oid, no, label, x, y = hit
    code = geo.ward(x, y)
    distance, way = geo.nearest(street, (x, y))
    if not code or distance is None or distance > 50:
        return None
    return observation(
        "N",
        "number_reference",
        f"{no} {label}",
        [oid, f"way/{way}"],
        Point(x, y),
        code,
        "moc_so_goc" if m[2] else "moc_so_lien_ke",
        distance_m=round(distance, 1),
    )


def numbered_lanes(roads):
    """Use only the actual, unique junction of an explicitly numbered lane and its parent."""
    for name, parts in roads.items():
        if not (m := re.fullmatch(r"ngõ ([1-9]\d{0,3}) (.+)", name)) or m[2] not in roads:
            continue
        junctions = []
        for oid, line in parts:
            for parent_id, parent in roads[m[2]]:
                if line.intersects(parent):
                    for pt in sh.get_parts(line.intersection(parent)):
                        if pt.geom_type == "Point":
                            junctions.append((f"way/{oid}", m[1], m[2], pt.x, pt.y))
        if hit := one_site(junctions):
            yield (m[1], m[2]), hit


def anchors(numbers, key, region, geo, junctions=None, *, extended=False):
    """Same parity, two real compact OSM anchors, no extrapolation across wards."""
    no, street = key
    if not no.isdigit() or not 2 < int(no) < 2000 or key in numbers:
        return None
    n = int(no)
    if extended and junctions is not None:
        raise ValueError("Extended estimates require house numbers, not junctions")
    pair = []
    used_lane = False
    for sign in [-1, 1]:
        for gap in range(2, 41 if extended else 21, 2):
            target = (str(n + sign * gap), street)
            values = numbers.get(target)
            if not values and junctions and target in junctions:
                values = [junctions[target]]
                used_lane = True
            if not values:
                continue
            selected = one_site(values)
            if not selected or not all(sh.contains_xy(region, *a[-2:]) for a in values):
                return None
            pair.append((gap, selected))
            break
    if len(pair) != 2:
        return None
    (left, a), (right, b) = pair
    length = meters(a, b)
    if used_lane and (length > 120 or left + right > 16):
        return None
    if extended and (a[0] == b[0] or length < left + right):
        return None
    max_gap, max_length = (48, 260) if extended else (24, 180)
    if left + right > max_gap or not 3 <= length <= max_length or length / (left + right) > 30:
        return None
    t = left / (left + right)
    xy = tuple(round(lo + (hi - lo) * t, 7) for lo, hi in zip(a[-2:], b[-2:], strict=True))
    code = geo.ward(*xy)
    if not code or not sh.contains_xy(region, *xy) or not all(geo.ward(*p[-2:]) == code for p in (a, b)):
        return None
    segment = sh.LineString([a[-2:], b[-2:]])
    if not region.covers(segment) or not geo.wards[code].covers(segment):
        return None
    for anchor in (a, b):
        gap, _ = geo.nearest(street, anchor[-2:])
        if gap is None or gap > 60:
            return None
    distance, way = geo.nearest(street, xy)
    if distance is None or distance > 60:
        return None
    if extended:
        return observation(
            "E",
            "extended_interpolation",
            f"{no} {street}",
            [a[0], b[0]],
            Point(xy),
            code,
            "noi_suy_mo_rong",
            street_id=way,
            distance_m=round(distance, 1),
            span_m=round(length, 1),
        )
    return observation(
        "I",
        "interpolation",
        f"{no} {street}",
        [a[0], b[0], f"way/{way}"],
        Point(xy),
        code,
        "noi_suy_co_moc_ngo" if used_lane else "noi_suy_cung_chan_le",
        distance_m=round(distance, 1),
        span_m=round(length, 1),
    )


class Matcher:
    def __init__(self, raw):
        self.geo = Geography(raw)
        self.junctions = dict(numbered_lanes(self.geo.roads))
        self.addresses = {a[0]: a for a in rows(raw / "hanoi_addresses.jsonl.gz")}
        self.landmarks = {a[0]: a for a in rows(raw / "hanoi_landmarks.jsonl.gz")}
        self.numbers = defaultdict(list)
        self.buildings = defaultdict(dict)
        self.areas = defaultdict(dict)
        for row in self.addresses.values():
            if key := reference(row[1], row[2]):
                self.numbers[key].append(row)
        for oid, kind, tag, names, no, street, x, y in self.landmarks.values():
            for name in names:
                if kind in {"building", "building:part", "office"} and (token := building(name)):
                    self.buildings[token][oid] = (oid, no, street, name, x, y)
                if kind == "place" and tag in {"hamlet", "village", "neighbourhood", "quarter"}:
                    self.areas["local", sector_key(name)][oid] = (oid, name, x, y)
                if kind == "landuse" and tag in {"industrial", "residential"}:
                    self.areas[tag, sector_key(name)][oid] = (oid, name, x, y)

    def audit(self, row, oid, method, keys):
        address = row["dia_chi"]
        named = method in {"building", "company_name", "local_building"}
        if named:
            _, _, _, names, no, street, x, y = self.landmarks[oid]
            label = next((n for n in names if building(n) in set(identifiers(address))), names[0])
            if method == "building" and not set(identifiers(address)).intersection(map(building, names)):
                raise ValueError(f"Changed building label for {oid}")
        else:
            _, no, street, x, y = self.addresses[oid]
            label = f"{no} {street}"
        geo = self.geo
        code = geo.ward(x, y)
        if not code:
            raise ValueError(f"Unassigned point {oid}")
        regions = geo.regions(address)
        inside = [(rid, g) for rid, g in regions if sh.contains_xy(g, x, y)]
        state = (
            "trong_ranh"
            if len(inside) == 1 and historic_name(address)
            else ("lech_ranh" if regions and not inside else "thieu_ranh")
        )
        key = reference(no, street)
        civic = before_ward(address)
        ambiguous = (
            len(regions) > 1 or unsafe_address(civic) or len(re.findall(r"\bsố(?: nhà)?\s*\d", civic)) > 1
        )
        exact = bool(
            key
            and (
                key in keys
                or (
                    not keys
                    and any(explicit_number(part, key) for part in civic.split(","))
                    and (not LANE.search(civic) or LANE.search(key[1]))
                )
            )
        )
        road = street_key(street)
        distance, way = geo.nearest(road, (x, y))
        options = {v[0]: v for k in set(keys) | {key} for v in self.numbers.get(k, [])}
        clustered = (
            named
            or len(options) <= 1
            or (state == "trong_ranh" and compact(list(options.values()), inside[0][1], geo, code))
        )
        known = set(road_keys(address, keys))
        same = bool(named and road and road in known)
        tier, reason = grade(
            state=state,
            exact=exact,
            clustered=clustered,
            distance=distance,
            ambiguous=ambiguous,
            conflict=named and bool((keys and no and not exact) or (known and road and road not in known)),
            same_street=same,
            previous=row["trang_thai_vi_tri"] == "cho_duyet_wemap",
        )
        return observation(
            tier,
            method,
            label,
            [oid],
            Point(x, y),
            code,
            reason,
            distance_m=round(distance, 1) if way else None,
            street_id=way,
            historic_id=inside[0][0] if state == "trong_ranh" else None,
        )

    def additional(self, row, region, keys):
        address = row["dia_chi"]
        if unsafe_address(before_ward(address)):
            return None
        direct = [v for k in keys for v in self.numbers.get(k, []) if sh.contains_xy(region, *v[-2:])]
        if match := one_site(direct):
            if self.geo.ward(*match[-2:]):
                return self.audit(row, match[0], "local_number", keys)
        if direct:
            return None
        # Full, non-generic building identifiers only. Resolve repeats within the old ward.
        options = {
            o: v
            for ident in identifiers(address)
            if len(ident) >= 4 and ident not in {"dong", "tang", "center", "tower", "phong", "trungtam"}
            for o, v in self.buildings.get(ident, {}).items()
            if sh.contains_xy(region, *v[-2:])
        }
        if b := one_site(list(options.values())):
            if self.geo.ward(*b[-2:]):
                return self.audit(row, b[0], "local_building", keys)
        if len(keys) == 1:
            return (
                anchors(self.numbers, keys[0], region, self.geo)
                or anchors(self.numbers, keys[0], region, self.geo, self.junctions)
                or number_landmark(self.numbers, keys[0], region, self.geo)
            )
        return None

    def context(self, address, region, keys):
        for key in road_keys(address, keys):
            pieces = []
            ids = []
            for way, g in self.geo.roads.get(key, []):
                if not region.intersects(g):
                    continue
                for part in sh.get_parts(region.intersection(g)):
                    if part.geom_type == "LineString" and part.length > 0:
                        ids.append(f"way/{way}")
                        pieces.append(part)
            if not pieces:
                continue
            line = sh.line_merge(sh.union_all(pieces))
            length = metric(line).length
            if not 5 <= length <= 6000:
                continue
            codes = [self.geo.codes[i] for i in self.geo.tree.query(line, predicate="covered_by")]
            return observation(
                "R",
                "alley" if LANE.search(key) else "street",
                key,
                ids,
                line,
                codes[0] if len(codes) == 1 else None,
                "tuyen_trong_dia_ban",
                span_m=round(length, 1),
            )
        for kind, name in SECTOR.findall(before_ward(address)):
            group = (
                "local"
                if kind in {"thôn", "làng", "xóm"}
                else ("residential" if kind in {"kđt", "khu đô thị"} else "industrial")
            )
            options = [
                v
                for v in self.areas.get((group, sector_key(name)), {}).values()
                if sh.contains_xy(region, *v[-2:])
            ]
            if len(options) == 1:
                oid, label, x, y = options[0]
                if code := self.geo.ward(x, y):
                    return observation("Z", "locality", label, [oid], Point(x, y), code, "moc_khu_vuc")
        return None

    def match(self, row, existing):
        status = row["trang_thai_vi_tri"]
        if status in {"da_duyet_dia_chi", "cung_ma_dia_chi_da_duyet", "thieu_dia_chi"}:
            return None
        address = row["dia_chi"]
        keys = number_keys(address)
        if existing:
            if any(normal(existing[k]) != normal(row[k]) for k in ("ten", "dia_chi")) or (
                normal(existing["ma_so"]).replace("-", "") != normal(row["ma_so"]).replace("-", "")
            ):
                raise ValueError("Stale candidate identity: " + row["site_id"])
            result = self.audit(row, existing["osm_id"], existing["phuong_phap"], keys)
            if result["ward_code"] != existing["ma_xa_osm"] or not sh.from_wkt(result["wkt"]).equals_exact(
                Point(float(existing["lon_osm"]), float(existing["lat_osm"])), 1e-6
            ):
                raise ValueError("Stale OSM coordinates: " + row["site_id"])
            return result
        if status != "chua_co_diem":
            raise ValueError("Missing candidate for " + row["site_id"])
        regions = self.geo.regions(address)
        if len(regions) != 1:
            return None
        region = regions[0][1]
        return self.additional(row, region, keys) or self.context(address, region, keys)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        yield from csv.DictReader(src)


def export(folder, raw, output):
    index = Matcher(raw)
    candidates = {}
    for candidate in read_csv(folder / "doanh_nghiep_cho_duyet.csv"):
        sid = candidate["site_id"]
        if not sid or sid in candidates:
            raise ValueError(f"Invalid or duplicate candidate {sid}")
        candidates[sid] = candidate
    seen = set()
    counts = Counter()
    temp = output.with_suffix(".tmp")
    with gzip.open(temp, "wt", encoding="utf8") as out:
        for row in read_csv(folder / "danh_ba_tong_hop.csv"):
            sid = row["site_id"]
            if not sid or sid in seen:
                raise ValueError(f"Invalid or duplicate site {sid}")
            seen.add(sid)
            item = index.match(row, candidates.pop(sid, None))
            counts[item["tier"] if item else row["trang_thai_vi_tri"]] += 1
            data = {k: row[k] for k in ("site_id", "ten", "dia_chi", "ma_so")}
            data["location"] = item
            out.write(json.dumps(data, ensure_ascii=False, allow_nan=False) + "\n")
    if not seen or candidates:
        raise ValueError("Empty directory or orphan candidates")
    temp.replace(output)
    return counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    print(export(args.folder, args.raw, args.output))
