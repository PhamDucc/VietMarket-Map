"""Screen unmapped sites against real POI names and historical geography. Never auto-verify."""

from collections import defaultdict
from pathlib import Path

from pipelines.location_keys import name_key, parse
from pipelines.location_match import Geography, Pin, Site, meters, read
from pipelines.outlet_dedup import clean
from pipelines.outlet_input import Row


def candidates(
    root: Path, rows: list[Row], mapped: set[str], repeated: set[str]
) -> tuple[int, list[tuple[str, str, str]]]:
    directory = root / "exports/hanoi/danh_ba_tong_hop.csv"
    if not directory.exists() or not (root / "raw/hanoi_historic_wards.json").exists():
        return 0, []
    sites = {
        r["site_id"]: Site(r["site_id"], r["ten"], r["dia_chi"])
        for r in read(directory)
        if r["trang_thai_vi_tri"] != "cung_ma_dia_chi_da_duyet"
    }
    geo = Geography(root / "raw", sites)
    idx: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        if r["layer"] not in ("base", "additional") and r["name"]:
            idx[name_key(r["name"])].append(r)
    out = []
    for sid in sorted(sites.keys() - mapped - repeated):
        s = sites[sid]
        key = name_key(s.name)
        if (
            len(key) < 6
            or len(key.split()) < 2
            or key in {"cua hang tap hoa", "quan ca phe", "nha hang", "cua hang"}
        ):
            continue
        matches = []
        for r in idx.get(key, []):
            p = Pin(
                r["id"],
                r["layer"],
                r["name"],
                r["address"] or "",
                r["ward"],
                (r["lon"], r["lat"]),
                r["score"] or 0,
                r["source"],
                r["license"],
            )
            if not geo.accepts(s, p):
                continue
            address = parse(p.address)
            if s.key and address and s.key != address:
                continue
            if (
                s.key
                and address
                or clean(s.name) == clean(p.name)
                or (s.key and " " + s.key.street + " " in " " + clean(p.address) + " ")
            ):
                matches.append(p)
        if matches and all(meters(p.xy, q.xy) <= 25 for p in matches for q in matches):
            best = max(matches, key=lambda x: x.score)
            out.append((sid, best.rid, "address" if s.key and parse(best.address) == s.key else "name_area"))
    return len(sites.keys() - mapped), out
