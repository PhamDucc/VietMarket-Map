"""Keep only linear OSM evidence for unresolved addresses. No road becomes a business pin."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from place_index import rows
from toa_do import normal, safe
from vn_address import address_keys, street_key


def street_ref(value):
    text = normal(value).lower()
    text = re.sub(r"\b(ngõ|ngách|hẻm)\s*(\d+[a-z]?(?:/\d+)*)\s+(?:đường|phố|đ\.)\s*", r"\1 \2 ", text)
    return street_key(text)


def road_for(address):
    text = normal(address).lower()
    if ";" in text or " và số " in text:
        return ""
    # Do not discard inner lanes when matching their parent street.
    if re.search(r"\b(?:ngách|hẻm)\b", text):
        return ""
    if re.search(r"\bngõ\b", text):
        if len(re.findall(r"\bngõ\b", text)) != 1:
            return ""
        text = re.sub(r"\bngõ\s*(\d+[a-z]?)\s*,\s*", r"ngõ \1 ", text)
        m = re.search(r"\bngõ\s*(\d+[a-z]?)\s+([^,;]+)", text)
        if not m or re.match(r"(?:phường|xã(?! đàn)|quận|huyện|tổ|thôn)\b", m[2]):
            return ""
        return street_ref("ngõ " + m[1] + " " + m[2])
    keys = address_keys(address)
    return street_ref(keys[0][1]) if len(keys) == 1 else ""


def read(file):
    with file.open(encoding="utf-8-sig", newline="") as src:
        yield from csv.DictReader(src)


def save(folder, name, fields, records):
    with (folder / name).open("w", encoding="utf-8-sig", newline="") as out:
        w = csv.writer(out)
        w.writerow(fields.split())
        for row in records:
            w.writerow([safe(cell) for cell in row])


def export(folder, roads):
    index = defaultdict(list)
    for oid, name, *_ in rows(roads):
        if name and (key := street_ref(name)) and len(key) > 3:
            index[key].append(oid)
    estimated = {r["site_id"] for r in read(folder / "uoc_tinh_noi_suy.csv")}
    by_id = {r["site_id"]: r["ma_xa_gis"] for r in read(folder / "doi_chieu_osm.csv")}
    links = []
    mentions = Counter()
    for row in read(folder / "danh_ba_tong_hop.csv"):
        sid = row["site_id"]
        code = row["ma_xa_gis"] or by_id.get(sid)
        if code:
            m = re.search(
                r"(?:^|,)\s*((?:phường|xã|thị trấn)\s+[^,]+),\s*((?:quận|huyện|thị xã)\s+[^,]+)",
                row["dia_chi"].lower(),
            )
            if m:
                mentions[normal(m[1]), normal(m[2]), code] += 1
        if row["trang_thai_vi_tri"] != "chua_co_diem" or sid in estimated:
            continue
        key = road_for(row["dia_chi"])
        if key and key in index:
            links.append(
                (
                    sid,
                    key,
                    "|".join(map(str, sorted(index[key]))),
                    "chi_trung_ten_tuyen",
                    "© OpenStreetMap contributors, ODbL 1.0",
                )
            )
    save(folder, "tuyen_tham_chieu.csv", "site_id ten_tuyen osm_way_ids trang_thai ghi_cong", links)
    options = Counter((name, district) for name, district, code in mentions)
    save(
        folder,
        "ten_cu_tham_khao.csv",
        "don_vi_cu cap_huyen_cu ma_xa_goi_y phien_ban so_ho_so so_lua_chon trang_thai",
        (
            (name, district, code, "VN-2025", n, options[name, district], "can_doi_chieu")
            for (name, district, code), n in sorted(mentions.items())
        ),
    )
    result = {
        "street_names_only": len(links),
        "alley_names_only": sum(k.startswith("ngõ ") for _, k, *_ in links),
        "old_names": len(options),
        "multiple_wards": sum(v > 1 for v in options.values()),
    }
    (folder / "tong_hop_tuyen.json").write_text(json.dumps(result, indent=2), "utf8")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("roads", type=Path)
    args = p.parse_args()
    print(export(args.folder, args.roads))
