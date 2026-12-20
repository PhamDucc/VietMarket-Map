"""Collect the public Hanoi listing sequentially and publish restartable local snapshots."""

import argparse
import contextlib
import csv
import datetime as dt
import json
import sqlite3
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

import lay_danh_sach as portal


@contextlib.contextmanager
def single_writer(name):
    lock = sqlite3.connect(name, timeout=0)
    try:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            raise SystemExit("Another worker already owns this task") from exc
        yield
    finally:
        lock.close()


def atomic_status(file, values):
    now = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    tmp = Path(file + ".tmp")
    tmp.write_text(json.dumps(dict(updated_utc=now, **values), ensure_ascii=False), encoding="utf8")
    # Windows can briefly deny replacement while a progress reader holds the file.
    for attempt in range(8):
        try:
            tmp.replace(file)
            break
        except PermissionError:
            if attempt == 7:
                raise
            time.sleep(0.25 * (attempt + 1))


def report(db, state, reason="", *, snapshot=False):
    page, total = db.execute("SELECT done,total FROM meta").fetchone()
    count, detailed = db.execute(
        "SELECT count(*),count(*) FILTER (WHERE chi_tiet='da_lay') FROM rows"
    ).fetchone()
    if snapshot:
        try:
            portal.export(db, "danh_ba.csv")
        except PermissionError:
            # The SQLite transaction is authoritative. Retry this CSV on the next snapshot.
            print("Close the open directory CSV to refresh it", flush=True)
    atomic_status(
        "crawl_status.json",
        dict(
            state=state,
            reason=reason,
            source=portal.INDEX,
            page=page,
            reported_rows=total,
            unique_site_ids=count,
            details_fetched=detailed,
            unaccounted_rows=max(0, total - count),
        ),
    )
    return page, total, count


def priority_details(db, file, client):
    """Enrich selected directory IDs using only URLs previously seen in the public listing."""
    with file.open(encoding="utf-8-sig", newline="") as stream:
        ids = list(dict.fromkeys(r["site_id"] for r in csv.DictReader(stream)))
    last_report = time.monotonic()
    for sid in ids:
        if time.monotonic() - last_report >= 60:
            report(db, "collecting")
            last_report = time.monotonic()
        if Path("pause-crawl").exists():
            return
        row = db.execute("SELECT nguon,chi_tiet FROM rows WHERE site_id=?", (sid,)).fetchone()
        if not row or row[1] == "da_lay":
            continue
        try:
            vals = portal.detail(client.get(row[0]))
        except HTTPError as exc:
            if exc.code in (404, 410):
                continue
            raise
        with db:
            db.execute(
                """UPDATE rows SET ma_so=?,tinh_trang=?,nganh=?,ngay_dang_ky=?,
            chi_tiet='da_lay',ngay_lay=? WHERE site_id=?""",
                (*vals, portal.now(), sid),
            )
        print("Details checked", sid, flush=True)


def crawl(db, cap=None, priority=None):
    start = db.execute("SELECT done FROM meta").fetchone()[0]
    client = None
    retries = 0
    if priority is not None and not Path("pause-crawl").exists():
        report(db, "collecting", snapshot=True)
        client = portal.Portal()
        priority_details(db, priority, client)
        if Path("pause-crawl").exists():
            report(db, "paused", snapshot=True)
            return
    while True:
        page, form, total = db.execute("SELECT done,form,total FROM meta").fetchone()
        if page and not form:
            if page * 10 < total:
                raise ValueError("Missing cursor for unfinished directory")
            report(db, "listing_finished", snapshot=True)
            return
        if Path("pause-crawl").exists() or (cap is not None and page - start >= cap):
            report(db, "paused", snapshot=True)
            return
        report(db, "collecting", snapshot=page == start or page % 5 == 0)
        try:
            if client is None:
                client = portal.Portal()
            portal.run(db, 1, 0, client=client)
        except (URLError, TimeoutError, ConnectionError) as exc:
            status = exc.code if isinstance(exc, HTTPError) else None
            reason = "HTTP " + str(status) if status else "connection error"
            if (status is not None and status not in {500, 502, 503, 504}) or retries >= 4:
                report(db, "stopped", reason, snapshot=True)
                raise SystemExit(reason) from None
            report(db, "retrying", reason, snapshot=True)
            time.sleep(30 * (2**retries))
            client = None
            retries += 1
        else:
            retries = 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max-pages", type=int)
    ap.add_argument(
        "--priority", type=Path, help="Fetch missing details for these site IDs before continuing the listing"
    )
    opts = ap.parse_args()
    if opts.max_pages is not None and opts.max_pages < 1:
        ap.error("Choose a positive page limit")
    with single_writer("directory-lock.sqlite"), contextlib.closing(portal.connect()) as db:
        try:
            crawl(db, opts.max_pages, opts.priority)
        except (OSError, ValueError, sqlite3.Error, KeyboardInterrupt) as exc:
            report(db, "stopped", f"{type(exc).__name__} {getattr(exc, 'errno', '')}", snapshot=True)
            raise SystemExit(
                type(exc).__name__ + ": check the directory and resume from the saved page"
            ) from None


if __name__ == "__main__":
    main()
