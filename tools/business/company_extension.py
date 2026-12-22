"""Produce a separate, opt-in E layer from the same OSM snapshot as company_map."""

import argparse
import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

import shapely as sh
from alley_points import Alleys
from company_map import (
    UNSAFE,
    anchors,
    before_ward,
    number_keys,
    observation,
    read_csv,
    unsafe_address,
)
from location_checks import LANE, Geography, historic_name
from place_index import reference, rows
from toa_do import flat
from vn_address import street_key


# Require the object identity, name, street and address context to agree.
# No embedded coordinates. A changed OSM label or house number invalidates an alias.
def numbered(name, alias, street, number, osm_number=None):
    """One audited spelling plus the complete street and unsuffixed civic number."""
    road = re.escape(flat(street))
    return (
        name,
        rf"\b{re.escape(alias)}\b",
        rf"(?<![\w/.,+–-]){number}\s+(?:(?:duong|pho) )?{road}\s*(?=,|$)",
        street,
        number if osm_number is None else osm_number,
    )


BUILDINGS = {
    "way/755111944": numbered("ho guom plaza", "ho guom plaza", "trần phú", "102", ""),
    "way/849491253": numbered("times tower", "times tower", "lê văn lương", "35"),
    "way/1582895756": numbered("au viet building", "au viet", "lê đức thọ", "1", ""),
    "way/840215537": numbered(
        "vincom center", "vincom center tran duy hung", "trần duy hưng", "119"
    ),
    "way/1117824227": numbered(
        "az lam vien complex", "az lam vien", "nguyễn phong sắc", "107"
    ),
    "way/849686721": numbered("viwaseen tower", "viwaseen", "tố hữu", "48"),
    "way/840982447": numbered(
        "toa nha capital place", "capital place", "liễu giai", "29"
    ),
    "way/615273091": numbered(
        "tower 1 times city", "tower 1 times city", "minh khai", "458", ""
    ),
    "way/901113625": numbered("toa nha detech", "detech", "tôn thất thuyết", "8"),
    "way/849828001": (
        "toa nha sudico",
        r"\bsudico \(hh3\)",
        r"\bduong me tri\b",
        "mễ trì",
        "",
    ),
    "way/738808129": (
        "happy star tower",
        r"\bhappy star tower\b",
        r"\bduong mai chi tho\b",
        "mai chí thọ",
        "",
    ),
    "way/542379921": (
        "chung cu hud3",
        r"\bhud3\s*tower\b",
        r"\b121\s*[-–]\s*123\s+(?:duong )?to hieu\b",
        "tô hiệu",
        "121-123",
    ),
    "way/136257265": (
        "viet tower",
        r"\bviet\s*tower\b",
        r"\bso 1 (?:pho )?thai ha\b",
        "thái hà",
        "1",
    ),
    "way/1582895927": (
        "trung tam thuong mai the garden",
        r"\bthe garden\b",
        r"\bduong me tri\b",
        "mễ trì",
        "",
    ),
    "way/853340551": (
        "golden park cau giay",
        r"\bgolden park\b",
        r"\bso 2 (?:duong )?pham van bach\b",
        "phạm văn bạch",
        "",
    ),
}
RANGE = r"([1-9]\d*[a-z]?)\s*[-–]\s*([1-9]\d*[a-z]?)"
ON_STREET = re.compile(r"(?<![\w./+–-])" + RANGE + r"\s*,?\s+([^,]+)")
UNIT_END = re.compile(r"\b(?:phòng|tầng|lô|căn|ngõ|ngách|thửa|lầu)\s*(?:số\s*)?$")
EXCLUDE = re.compile(r"\b(?:thôn|đội|xóm|cụm|km|lô|tổ|khu công nghiệp)\b")


class Extension:
    def __init__(self, raw):
        self.geo = Geography(raw)
        self.numbers = defaultdict(list)
        self.ranges = defaultdict(list)
        for row in rows(raw / "hanoi_addresses.jsonl.gz"):
            _, no, street, *_ = row
            if match := re.fullmatch(RANGE, no.strip().lower()):
                self.ranges[match[1], match[2], street_key(street)].append(row)
            elif key := reference(no, street):
                self.numbers[key].append(row)
        self.buildings = {
            b[0]: b for b in rows(raw / "hanoi_landmarks.jsonl.gz") if b[0] in BUILDINGS
        }

    def point(self, method, oid, xy, street, label, regions, address):
        code = self.geo.ward(*xy)
        distance, way = self.geo.nearest(street, xy)
        if not code or distance is None or distance > 60:
            return None
        history = None
        if len(regions) == 1 and sh.contains_xy(regions[0][1], *xy):
            if historic_name(address):
                history = regions[0][0]
            reason = (
                "ten_toa_nha_va_duong"
                if method == "building_alias"
                else "trung_dai_so_va_duong"
            )
        elif (
            not regions
            and method == "building_alias"
            and oid == "way/542379921"
            and code == "09556"
            and "quan ha dong" in flat(address)
        ):
            reason = "toa_nha_trung_dai_so_thieu_ranh_cu"
        else:
            return None
        return observation(
            "E",
            method,
            label,
            [oid],
            sh.Point(xy),
            code,
            reason,
            street_id=way,
            distance_m=round(distance, 1),
            historic_id=history,
        )

    def match(self, address):
        text = before_ward(address)
        regions = self.geo.regions(address)
        if UNSAFE.search(text) or len(re.findall(r"\bsố(?: nhà)?\s*\d", text)) > 1:
            return None
        if not LANE.search(text):
            # Never read the tail of a compound house number as a standalone number.
            text = re.sub(r"(?<=\d)\s*([/–+-])\s*(?=\d)", r"\1", text)
            token = flat(text)
            for oid, (name, alias, pattern, street, number) in BUILDINGS.items():
                match = re.search(pattern, token)
                if not match or not re.search(alias, token):
                    continue
                start = match.start()
                if re.search(
                    r"\b(?:phong|tang|lo|can|ngo|ngach|thua|lau)\s*(?:so\s*)?$",
                    token[:start],
                ):
                    return None
                if token[start].isdigit() and re.search(r"[\w/+.–-]$", token[:start]):
                    return None
                obj = self.buildings.get(oid)
                if not obj or obj[1] != "building" or obj[4] != number:
                    return None
                label = next((s for s in obj[3] if flat(s) == name), None)
                if not label or (obj[5] and street_key(obj[5]) != street):
                    return None
                return self.point(
                    "building_alias", oid, obj[-2:], street, label, regions, address
                )
            ranges = list(ON_STREET.finditer(text))
            if len(ranges) == 1:
                m = ranges[0]
                if UNIT_END.search(text[: m.start()]):
                    return None
                street = street_key(m[3])
                possible = self.ranges.get((m[1], m[2], street), [])
                if len(possible) == 1:
                    oid, no, name, x, y = possible[0]
                    return self.point(
                        "address_range",
                        oid,
                        (x, y),
                        street,
                        f"{no} {name}",
                        regions,
                        address,
                    )
        if len(regions) != 1 or unsafe_address(text) or EXCLUDE.search(text):
            return None
        keys = number_keys(address)
        if len(keys) != 1 or (LANE.search(text) and not LANE.search(keys[0][1])):
            return None
        item = anchors(self.numbers, keys[0], regions[0][1], self.geo, extended=True)
        if item and historic_name(address):
            item["historic_id"] = regions[0][0]
        return item


def eligible(folder):
    """Cross-check both snapshots, including records with no previous geometry."""
    base = {}
    for item in rows(folder / "company_map.jsonl.gz"):
        sid = item["site_id"]
        if not sid or sid in base:
            raise ValueError("Invalid or duplicate base record")
        base[sid] = item
    for row in read_csv(folder / "danh_ba_tong_hop.csv"):
        item = base.pop(row["site_id"], None)
        if not item or any(item[k] != row[k] for k in ("ten", "dia_chi", "ma_so")):
            raise ValueError("Stale base map or directory")
        if row["trang_thai_vi_tri"] != "chua_co_diem" or not row["dia_chi"].strip():
            continue
        if item["location"] is None or item["location"]["tier"] in {"N", "Z", "R"}:
            yield item
    if base:
        raise ValueError("Missing directory rows")


def export(folder, raw, output):
    inputs = {folder / "company_map.jsonl.gz", folder / "danh_ba_tong_hop.csv"}
    inputs.update(
        raw / f
        for f in (
            "hanoi_addresses.jsonl.gz",
            "hanoi_landmarks.jsonl.gz",
            "hanoi_roads.jsonl.gz",
            "hanoi_historic_wards.json",
            "hn_126_danso_2025.geojson",
        )
    )
    if output.resolve() in {p.resolve() for p in inputs}:
        raise ValueError("Choose a separate output file")
    index = Extension(raw)
    alleys = Alleys(index.geo, raw)
    counts = Counter()
    with NamedTemporaryFile(dir=output.parent, suffix=".tmp", delete=False) as staged:
        temp = Path(staged.name)
    try:
        with gzip.open(temp, "wt", encoding="utf8") as out:
            for item in eligible(folder):
                if loc := index.match(item["dia_chi"]) or alleys.estimate(item):
                    item["location"] = loc
                    counts[loc["method"]] += 1
                    out.write(
                        json.dumps(item, ensure_ascii=False, allow_nan=False) + "\n"
                    )
        if not counts:
            raise ValueError("No eligible observations")
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
    return dict(counts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    print(export(args.folder, args.raw, args.output))
