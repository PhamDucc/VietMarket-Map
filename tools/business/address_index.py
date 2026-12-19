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
EXCLUDE = re.compile(r"^(?:ngõ|ngách|hẻm|tầng|nhà|tòa|toà|lô|khu|thôn|xóm|tổ|phường|xã)\b", re.I)


def key(number, street):
    number = toa_do.normal(number).lower()
    street = STREET.sub("", toa_do.normal(street))
    if not NUMBER.fullmatch(number) or len(street) < 3 or EXCLUDE.match(street):
        return None
    if not all(c.isalnum() or c in " -." for c in street):
        return None
    return number, street.casefold()


def address_key(address):
    match = SIMPLE.fullmatch(toa_do.normal(address.split(",")[0]))
    return key(*match.groups()) if match else None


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
