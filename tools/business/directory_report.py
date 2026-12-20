"""Export a local, credential-free review snapshot from the active public directory."""

import argparse
import contextlib
import csv
import json
import sqlite3
import time
from collections import Counter
from pathlib import Path

import address_index
import consolidate
import lay_danh_sach as portal
import review_queue
import toa_do
from collect_hanoi import atomic_status, single_writer


def readonly(file):
    return sqlite3.connect(file.resolve().as_uri() + "?mode=ro", uri=True, timeout=15)


def status(path):
    try:
        return json.loads(path.read_text("utf8"))
    except FileNotFoundError:
        return {}


def report(source, destination, maps=None, annex=None, approved=None):
    source = source.resolve()
    destination = destination.resolve()
    if source == destination:
        raise ValueError("Choose an output folder separate from the running workers")
    destination.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(readonly(source / "danh_ba.sqlite")) as db, db:
        db.execute("BEGIN")
        page, total = db.execute("SELECT done,total FROM meta").fetchone()
        n, addresses, tax, details = db.execute("""SELECT count(*),count(distinct nullif(trim(dia_chi),'')),
            count(distinct CASE WHEN length(ma_so)=10 AND ma_so NOT GLOB '*[^0-9]*' THEN ma_so END),
            count(*) FILTER(WHERE chi_tiet='da_lay') FROM rows""").fetchone()
        portal.export(db, str(destination / "danh_ba.csv"))
    selected = source / "selected.csv"
    sites, queries = toa_do.data(
        destination / "danh_ba.csv", selected=selected if selected.exists() else None
    )
    file = source / "tra_cuu.sqlite"
    if file.exists():
        cache = readonly(file)
    else:
        cache = sqlite3.connect(":memory:")
        cache.execute("CREATE TABLE cache(k TEXT PRIMARY KEY, stamp TEXT, matches TEXT)")
    with contextlib.closing(cache), cache, contextlib.chdir(destination):
        cache.execute("BEGIN")
        keys = {k for (k,) in cache.execute("SELECT k FROM cache")} & queries.keys()
        toa_do.export(cache, sites, Counter(k for _, k, _, _ in sites if k))
    queue = review_queue.write_review_queue(destination / "ung_vien.csv", destination / "hang_doi_duyet.csv")
    assert len(queue) == n
    counts = Counter(row["goi_y"] for row in queue)
    data = dict(
        source=portal.INDEX,
        reported_rows=total,
        pages_read=page,
        listing_rows_scanned=min(page * 10, total),
        unique_site_ids=n,
        raw_addresses=addresses,
        unique_tax_codes_10_digits=tax,
        details_fetched=details,
        eligible_unique_queries=len(queries),
        cached_addresses=len(keys),
        outstanding_queries=len(queries) - len(keys),
        sites_with_candidates=sum(bool(r["ung_vien_tot_nhat"]) for r in queue),
        suggested_for_review=counts["uu_tien_duyet"],
        crawl_state=status(source / "crawl_status.json").get("state", "unknown"),
    )
    candidates = []
    if maps:
        if len(maps) == 3:
            from place_index import match_all

            inputs = [destination / "danh_ba.csv"]
            if annex:
                inputs.append(annex)
            candidates, estimates = match_all(inputs, maps[2], maps[1])
            data["osm_methods"] = dict(Counter(r["phuong_phap"] for r in candidates))
            approved_ids = (
                {f["properties"]["site_id"] for f in json.loads(approved.read_text("utf-8-sig"))["features"]}
                if approved
                else set()
            )
            estimates = [r for r in estimates if r["site_id"] not in approved_ids]
            data["estimates_only"] = len(estimates)
            with (destination / "uoc_tinh_noi_suy.csv").open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=[
                        "site_id",
                        "ten",
                        "dia_chi",
                        "so_nha",
                        "duong",
                        "lon",
                        "lat",
                        "ma_xa_gis",
                        "moc_truoc",
                        "moc_sau",
                        "khoang_cach_m",
                        "trang_thai",
                        "ghi_cong",
                    ],
                )
                writer.writeheader()
                for r in estimates:
                    writer.writerow({k: toa_do.safe(v) for k, v in r.items()})
        else:
            candidates = address_index.matches(destination / "danh_ba.csv", *maps)
        address_index.export(candidates, destination / "doi_chieu_osm.csv")
        data["osm_address_sites"] = len(candidates)
        data["unique_osm_addresses"] = len({r["osm_id"] for r in candidates})
    data["combined"] = consolidate.write_bundle(
        destination,
        annex,
        approved,
        maps[1] if maps else None,
        candidates,
        {r["site_id"] for r in queue if r["ung_vien_tot_nhat"]},
    )
    attempts = status(source / "wemap_status.json")
    data["last_wemap_batch_state"] = attempts.get("state", "unknown")
    data["last_wemap_attempts"] = attempts.get("attempts", 0)
    atomic_status(str(destination / "tong_hop.json"), data)
    return data


def monitor(source, destination, interval, osm=None, annex=None, approved=None, landmarks=None):
    maps = (address_index.load_index(osm), address_index.boxes()) if osm else None
    if landmarks:
        from place_index import Places

        maps = (None, address_index.boxes(), Places(osm, landmarks))
    destination.mkdir(parents=True, exist_ok=True)
    with single_writer(str(source / "report-lock.sqlite")):
        while True:
            try:
                summary = report(source, destination, maps, annex, approved)
            except PermissionError:
                if not interval:
                    raise
            else:
                print("Review snapshot", summary["pages_read"], summary["unique_site_ids"], flush=True)
                if not interval:
                    return
                now = time.time()
                if not any(
                    (source / file).exists()
                    and now - (source / file).stat().st_mtime < 1200
                    and status(source / file).get("state") in states
                    for file, states in [
                        ("crawl_status.json", {"collecting", "retrying"}),
                        ("wemap_status.json", {"waiting_for_key", "processing", "waiting_for_listing"}),
                    ]
                ):
                    return
            time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--interval", type=int, default=0, help="Seconds between updates. Zero exports once.")
    parser.add_argument("--osm", type=Path, help="Local house-number index from pipelines.hanoi_addresses")
    parser.add_argument("--annex", type=Path, help="Include the normalized industrial directory CSV")
    parser.add_argument(
        "--approved", type=Path, help="Revalidate reviewed GeoJSON against the directory and boundaries"
    )
    parser.add_argument(
        "--landmarks", type=Path, help="Use named buildings and offline civic number matching"
    )
    args = parser.parse_args()
    if args.landmarks and not args.osm:
        parser.error("--landmarks requires --osm")
    if args.approved and not args.osm:
        parser.error("Include --osm with --approved for the reviewed map export")
    if args.interval and args.interval < 30:
        parser.error("Minimum interval is 30 seconds")
    monitor(
        args.source.resolve(),
        args.destination.resolve(),
        args.interval,
        args.osm,
        args.annex,
        args.approved,
        args.landmarks,
    )
