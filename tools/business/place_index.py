"""Reconcile Hanoi civic numbers and building names offline. All results require review."""

import gzip
import json
import math
import re
from collections import defaultdict
from functools import lru_cache

import gis
import toa_do
from address_index import address_key
from vn_address import address_keys, street_key

LABEL = re.compile(r"\b(?:toa(?: nha)?|thap|chung cu|cao oc|building|tower)\s+")
STREET = re.compile(r"(?:^|,\s*|\s+\d+[a-z]?\s+)(?:đường|phố|đ\.)\s*([^,;]+)", re.I)
JUNK = {"danang", "vanphong", "trungtam", "dichvu", "hanghoa", "chungcu", "thuongmai", "nhavanphong"}
OSM = "https://www.openstreetmap.org/"


def rows(path):
    with gzip.open(path, "rt", encoding="utf8") as src:
        for line in src:
            yield json.loads(line)


def meters(a, b):
    return math.hypot((a[-2] - b[-2]) * 104000, (a[-1] - b[-1]) * 111300)


def building(name):
    name = LABEL.sub("", toa_do.flat(name), count=1) if LABEL.match(toa_do.flat(name)) else toa_do.flat(name)
    text = re.sub(r"\s+(?:tower|building|towers)$", "", name)
    key = re.sub(r"[\s.-]", "", text)
    if re.fullmatch("[a-z0-9]{3,60}", key) and key not in JUNK and len(re.findall("[a-z]", key)) >= 3:
        return key
    return ""


def identifiers(address):
    for chunk in toa_do.flat(address).split(","):
        m = LABEL.search(chunk)
        if m:
            name = re.split(r"\s+(?:so|duong|pho|ngo|lo|tang)\s+|\s+-\s+", chunk[m.end() :])[0]
        elif re.search(r"\b(?:tower|building)s?$", chunk):
            name = re.sub(r"^ *(?:tang|phong) [0-9a-z]+ ", "", chunk)
        else:
            continue
        if token := building(name):
            yield token


def one_site(values):
    """One object, or multiple representations of the same compact address."""
    if not values or len(values) > 12:
        return None
    if any(meters(a, b) > 25 for a in values for b in values):
        return None
    return min(values, key=lambda v: (not v[0].startswith("way/"), v[0]))


def reference(no, street):
    number = toa_do.normal(no).lower()
    if not re.fullmatch(r"\d{1,5}[a-z]?(?:/\d+[a-z]?)*", number):
        return None
    key = street_key(street)
    if key and len(key) >= 3 and not key.isnumeric():
        return number, key
    return None


class Places:
    def __init__(self, addresses, landmarks):
        self.numbers = defaultdict(list)
        self.buildings = defaultdict(dict)
        self.companies = defaultdict(dict)
        for row in rows(addresses):
            if key := reference(*row[1:3]):
                self.numbers[key].append(row)
        for oid, kind, _tag, names, no, street, x, y in rows(landmarks):
            for name in names:
                if kind in {"building", "building:part", "office"} and (token := building(name)):
                    self.buildings[token][oid] = (oid, no, street, name, x, y)
                full = toa_do.flat(name)
                if len(full) >= 18 and full.startswith(("cong ty ", "chi nhanh cong ty ")):
                    self.companies[full][oid] = (oid, no, street, name, x, y)

    def find(self, record):
        address = record["dia_chi"]
        if re.search(r"\b(?:đối diện|bên cạnh|gần|phía sau|cách số|ngã tư|ngã ba)\b", address, re.I):
            return None
        keys = set(address_keys(address))
        if ";" in address or len(re.findall(r"\bsố(?: nhà)?\s*\d", address, re.I)) > 1:
            return None
        if not keys and (legacy := address_key(address)):
            keys.add((legacy[0], street_key(legacy[1])))
        if not keys and not re.search(r"\b(?:ngõ|ngách|hẻm|tổ|thôn|xóm)\b", address, re.I):
            m = re.search(r"\bsố(?: nhà)?\s*\d", address, re.I)
            if m and not re.search(
                r"(?:^\d+[a-z]?\s+[a-zđ]|\b\d+[a-z]?\s+(?:phố|đường)\b)", address[: m.start()], re.I
            ):
                keys.update(address_keys(address[m.start() :]))
        key = min(keys, default=None)
        direct = [row for alias in sorted(keys) for row in self.numbers.get(alias, [])]
        hit = one_site(direct)
        if hit:
            return (*hit, "house_number" if len(direct) == 1 else "nearby_duplicates")
        names = {oid: v for ident in identifiers(address) for oid, v in self.buildings.get(ident, {}).items()}
        source = "building"
        if not names:
            names = self.companies.get(toa_do.flat(record["ten"]), {})
            source = "company_name"
        if not names:
            return None
        streets = {k[1] for k in keys} if key else {street_key(s) for s in STREET.findall(address)}
        choices = []
        for oid, no, street, name, x, y in names.values():
            if street and streets and street_key(street) not in streets:
                continue
            if no and key and no.lower() != key[0]:
                continue
            if not (street and streets) and (len(names) > 1 or len(building(name)) < 6):
                continue
            if source == "company_name" and not (street and streets):
                continue
            if direct and not any(meters(r, (x, y)) < 35 for r in direct):
                continue
            choices.append((oid, no, street, name, x, y))
        if v := one_site(choices):
            oid, no, street, name, x, y = v
            return oid, name, (" ".join([no, street])).strip(), x, y, source
        return None

    def interpolate(self, key, boundaries):
        # Never substitute a street midpoint for a missing business.
        if not key or key in self.numbers or not key[0].isdigit() or not 2 < int(key[0]) < 2000:
            return None
        number, street = int(key[0]), key[1]
        if re.search(r"\b(?:ngõ|ngách|hẻm)\b", street):
            return None
        around = []
        for sign in (-1, 1):
            for distance in range(2, 11, 2):
                values = self.numbers.get((str(number + sign * distance), street))
                if values:
                    if len(values) != 1:
                        return None
                    around.append((distance, values[0]))
                    break
        if len(around) != 2:
            return None
        (left, a), (right, b) = around
        dist = meters(a, b)
        if left + right > 10 or not 3 <= dist <= 120:
            return None
        t = left / (left + right)
        x, y = (round(lo + (hi - lo) * t, 7) for lo, hi in zip(a[-2:], b[-2:], strict=True))
        code = gis.locate(x, y, boundaries)
        if not code.isdigit() or not all(gis.locate(*row[-2:], boundaries) == code for row in (a, b)):
            return None
        return dict(
            so_nha=number,
            duong=street,
            lon=x,
            lat=y,
            ma_xa_gis=code,
            moc_truoc=OSM + a[0],
            moc_sau=OSM + b[0],
            khoang_cach_m=round(dist, 1),
            trang_thai="uoc_tinh_noi_suy",
            ghi_cong="© OpenStreetMap contributors, ODbL 1.0",
        )


def match_all(files, places, boundaries):
    candidates = []
    estimates = []
    locate = lru_cache(maxsize=50000)(lambda x, y: gis.locate(x, y, boundaries))
    for file in files:
        for r, k, reason, q in toa_do.data(file)[0]:
            if not k and not (
                reason == "dia_chi_it_chi_tiet" and len(q) <= 400 and "@" not in q and "://" not in q
            ):
                continue
            item = {col: r[col] for col in ("site_id", "ten", "dia_chi")}
            expected = r.get("ma_xa_du_kien")
            found = places.find(r)
            if not found:
                keys = address_keys(r["dia_chi"])
                if (
                    len(keys) == 1
                    and (estimate := places.interpolate(keys[0], boundaries))
                    and (not expected or estimate["ma_xa_gis"] == expected)
                ):
                    estimates.append({**item, **estimate})
                continue
            oid, no, street, x, y, kind = found
            ward = locate(x, y)
            if not ward.isdigit() or (expected and expected != ward):
                continue
            candidates.append(
                dict(
                    **item,
                    query=f"{no} {street}".strip() + ", Hà Nội",
                    osm_id=oid,
                    lon=x,
                    lat=y,
                    ma_xa_gis=ward,
                    nguon=OSM + oid,
                    ghi_cong="© OpenStreetMap contributors, ODbL 1.0",
                    trang_thai="can_xac_minh_dia_chi",
                    phuong_phap=kind,
                )
            )
    return candidates, estimates
