"""Exact street and house-number matches for review. Never assign verified coordinates."""

import argparse
import csv
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

import toa_do
from gis import boxes, locate

NUMBER = re.compile(r"^\d{1,5}[a-z]?$", re.I)
SIMPLE = re.compile(r"^(?:số(?: nhà)?\s+)?(\d{1,5}[a-z]?)\s+(.+)$", re.I)
STREET = re.compile(r"^(?:đường|phố|phố|đ\.)\s+", re.I)
EXCLUDE = re.compile(r"^(?:ngõ|ngách|hẻm|tầng|nhà|tòa|toà|lô|khu|thôn|xóm|tổ|phường|xã(?!\s+đàn\b))\b", re.I)


def key(number, street):
    number = toa_do.normal(number).lower()
    street = STREET.sub("", toa_do.normal(street))
    if not NUMBER.fullmatch(number) or len(street) < 3 or EXCLUDE.match(street):
        return None
    if not street[0].isalnum() or not all(c.isalnum() or c in " -." for c in street):
        return None
    return number, street.casefold()


UNIT = re.compile(
    r"^(?:tầng|tòa|toà|cao ốc|văn phòng|phòng|căn|sảnh|ki[ -]?ốt|gian hàng|khối|tháp|trung tâm thương mại|tttm|lầu|p\.|vp|tổ hợp|chung cư)\b",
    re.I,
)
ALLEY = re.compile(r"\b(?:ngõ|ngách|hẻm|kiệt\s+\d+|xóm|thôn|đội\s+\d+|tổ dân phố|dãy|khu tập thể)\b", re.I)
HOUSE_ONLY = re.compile(r"^(?:số(?: nhà)?\s*)?(\d{1,5}[a-z]?)$", re.I)
AREA = re.compile(
    r"^(?:phường|xã(?!\s+đàn\b)|thị trấn|quận|huyện|thị xã|thành phố|tp[ .]|p\.|q\.|tp$|hà nội|việt nam)\b",
    re.I,
)


def address_key(address):
    """Match a single street number, never use an alley's entrance as a house."""
    parts = [toa_do.normal(p) for p in address.split(",") if p.strip()]
    if not parts:
        return None
    where = next((i for i, p in enumerate(parts) if AREA.match(p)), len(parts))
    parts = parts[:where]
    if any(ALLEY.search(p) for p in parts):
        return None
    for i, part in enumerate(parts[:5]):
        if i and not UNIT.match(parts[0]):
            return None
        simple = SIMPLE.fullmatch(part)
        if simple:
            result = key(*simple.groups())
            end = i + 1
        elif (n := HOUSE_ONLY.fullmatch(part)) and i + 1 < len(parts):
            result = key(n[1], parts[i + 1])
            end = i + 2
        else:
            if not i and not UNIT.match(part):
                return None
            if re.search(r"^(?:số\b|[0-9])", part, re.I):
                return None
            continue
        if not result or any(SIMPLE.fullmatch(p) or HOUSE_ONLY.fullmatch(p) for p in parts[end:]):
            return None
        return result
    return None


def load_index(path):
    index = defaultdict(list)
    with gzip.open(path, "rt", encoding="utf8") as f:
        for line in f:
            oid, no, street, x, y = json.loads(line)
            address = key(no, street)
            if address:
                index[address].append((oid, no, street, x, y))
    return index


def matches(file, index, boundaries):
    output = []
    for record, k, _, _ in toa_do.data(file)[0]:
        match = address_key(record["dia_chi"])
        options = index.get(match, [])
        if not k or len(options) != 1:
            continue
        oid, no, street, x, y = options[0]
        ward = locate(x, y, boundaries)
        if not ward.isdigit() or record.get("ma_xa_du_kien") not in (None, "", ward):
            continue
        output.append(
            dict(
                site_id=record["site_id"],
                ten=record["ten"],
                dia_chi=record["dia_chi"],
                query=f"{no} {street}, Hà Nội",
                osm_id=oid,
                lon=x,
                lat=y,
                ma_xa_gis=ward,
                nguon="https://www.openstreetmap.org/" + oid,
                ghi_cong="© OpenStreetMap contributors, ODbL 1.0",
                trang_thai="can_xac_minh_dia_chi",
            )
        )
    return output


def export(records, output):
    fields = [
        "site_id",
        "ten",
        "dia_chi",
        "query",
        "osm_id",
        "lon",
        "lat",
        "ma_xa_gis",
        "nguon",
        "ghi_cong",
        "trang_thai",
        "phuong_phap",
    ]
    tmp = output.with_name(output.name + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in records:
            writer.writerow({k: toa_do.safe(v) for k, v in row.items()})
    tmp.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("osm", type=Path)
    parser.add_argument("-o", "--output", type=Path, default=Path("doi_chieu_osm.csv"))
    args = parser.parse_args()
    if args.output.resolve() in (args.directory.resolve(), args.osm.resolve()):
        parser.error("Select a separate output path")
    candidates = matches(args.directory, load_index(args.osm), boxes())
    export(candidates, args.output)
    print(
        "Sites pending review:",
        len(candidates),
        "Distinct mapped addresses:",
        len({r["osm_id"] for r in candidates}),
    )
