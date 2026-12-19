"""Reconcile source records for review without inferring a business or copying a location."""

import csv
import json
import math
import re
from collections import Counter
from pathlib import Path

import gis
from toa_do import cleanq, normal, safe

FIELDS = [
    "site_id",
    "ten",
    "ma_so",
    "loai_hinh",
    "dia_chi",
    "nganh",
    "tinh_trang",
    "nguon",
    "ngay_lay",
    "chi_tiet",
    "khu",
    "ngay_cong_bo",
    "ghi_chu",
    "nghi_trung_ten_dia_chi",
    "cung_ma_va_dia_chi",
    "trang_thai_vi_tri",
    "lon",
    "lat",
    "ma_xa_gis",
    "nguon_toa_do",
    "bang_chung",
    "ghi_cong",
]


def directory(paths):
    rows = {}
    for path in paths:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                sid = normal(row["site_id"])
                code = normal(row.get("ma_so")).replace("-", "")
                if (
                    not sid
                    or sid in rows
                    or not normal(row["ten"])
                    or None in row
                    or (code and not re.fullmatch(r"[0-9]{10}(?:[0-9]{3})?", code))
                ):
                    raise ValueError("Check company identity and CSV structure")
                rows[sid] = {k: normal(row.get(k)) for k in FIELDS[:13]}
                rows[sid].update(site_id=sid, ma_so=code)
    return rows


def points(rows, path, boundaries):
    accepted = {}
    if path is None:
        return accepted
    for feature in json.loads(path.read_text(encoding="utf-8-sig"))["features"]:
        p = feature["properties"]
        sid = p["site_id"]
        r = rows.get(sid)
        x, y = feature["geometry"]["coordinates"]
        if (
            not r
            or sid in accepted
            or r["ten"] != normal(p["ten"])
            or not r["dia_chi"]
            or r["dia_chi"].casefold() != normal(p["dia_chi"]).casefold()
            or r["ma_so"] != normal(p.get("ma_so")).replace("-", "")
            or r.get("chi_tiet") == "can_cap_nhat"
            or not normal(p["bang_chung"])
            or not normal(p["nguon_toa_do"])
            or feature["geometry"]["type"] != "Point"
            or not all(map(math.isfinite, (x, y)))
            or not re.fullmatch("[0-9]{5}", p["ma_xa_gis"])
            or gis.locate(x, y, boundaries) != p["ma_xa_gis"]
        ):
            raise ValueError(f"Stale or invalid review for site {sid}")
        accepted[sid] = dict(
            lon=x, lat=y, **{k: p.get(k, "") for k in ("ma_xa_gis", "nguon_toa_do", "bang_chung", "ghi_cong")}
        )
    return accepted


def site_key(r):
    if not r["ma_so"] or not r["dia_chi"]:
        return None
    return r["ma_so"], cleanq(r["dia_chi"]).casefold()


def name_key(r):
    if not r["dia_chi"]:
        return None
    return r["ten"].casefold(), cleanq(r["dia_chi"]).casefold()


def summarize(rows, accepted, osm, wemap):
    names = Counter(name_key(r) for r in rows.values())
    codes = Counter(site_key(r) for r in rows.values())
    approved_keys = {site_key(rows[sid]) for sid in accepted} - {None}
    stats = Counter()
    for sid, r in rows.items():
        identity = site_key(r)
        name = name_key(r)
        r["nghi_trung_ten_dia_chi"] = "co" if name and names[name] > 1 else ""
        r["cung_ma_va_dia_chi"] = "co" if identity and codes[identity] > 1 else ""
        if sid in accepted:
            state = "da_duyet_dia_chi"
            r.update(accepted[sid])
        elif identity in approved_keys:
            state = "cung_ma_dia_chi_da_duyet"
        elif not r["dia_chi"]:
            state = "thieu_dia_chi"
        elif r["chi_tiet"] == "can_cap_nhat":
            state = "kiem_tra_lai_ho_so"
        elif sid in wemap:
            state = "cho_duyet_wemap"
        elif sid in osm:
            state = "cho_duyet_osm"
        else:
            state = "chua_co_diem"
        r["trang_thai_vi_tri"] = state
        stats[state] += 1
    return dict(
        source_records=len(rows),
        distinct_parent_codes=len({r["ma_so"] for r in rows.values() if len(r["ma_so"]) == 10}),
        distinct_registration_codes=len({r["ma_so"] for r in rows.values()} - {""}),
        possible_duplicate_name_address_groups=sum(k is not None and v > 1 for k, v in names.items()),
        address_status=dict(stats),
    )


def write_bundle(folder: Path, annex, approved, boundaries, candidates, wemap):
    paths = [folder / "danh_ba.csv"]
    if annex:
        paths.append(annex)
    rows = directory(paths)
    accepted = points(rows, approved, boundaries)
    stats = summarize(rows, accepted, {r["site_id"] for r in candidates}, wemap)
    dst = folder / "danh_ba_tong_hop.csv"
    tmp = dst.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows.values():
            writer.writerow({k: safe(v) for k, v in row.items()})
    tmp.replace(dst)
    # A map feature represents a house number, with zero claims of business activity.
    by_address = {}
    for c in candidates:
        sid = c["site_id"]
        if rows[sid]["trang_thai_vi_tri"] not in {"cho_duyet_osm", "cho_duyet_wemap"}:
            continue
        feature = by_address.setdefault(
            c["osm_id"],
            dict(
                type="Feature",
                geometry=dict(type="Point", coordinates=[c["lon"], c["lat"]]),
                properties=dict(
                    osm_id=c["osm_id"],
                    query=c["query"],
                    ma_xa_gis=c["ma_xa_gis"],
                    nguon=c["nguon"],
                    ghi_cong=c["ghi_cong"],
                    review="pending",
                    site_ids=[],
                ),
            ),
        )
        feature["properties"]["site_ids"].append(sid)
    preview = folder / "dia_chi_cho_duyet.geojson"
    tmp = preview.with_suffix(".geojson.tmp")
    tmp.write_text(
        json.dumps(
            dict(type="FeatureCollection", features=list(by_address.values())),
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf8",
    )
    tmp.replace(preview)
    stats["pending_osm_features"] = len(by_address)
    return stats
