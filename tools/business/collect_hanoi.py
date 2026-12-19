"""Collect the public Hanoi listing sequentially and publish restartable local snapshots."""

import argparse
import contextlib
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
    tmp.replace(file)


def report(db, state, reason="", *, snapshot=False):
    page, total = db.execute("SELECT done,total FROM meta").fetchone()
    count = db.execute("SELECT count(*) FROM rows").fetchone()[0]
    if snapshot:
        portal.export(db, "danh_ba.csv")
    atomic_status(
        "crawl_status.json",
        dict(
            state=state,
            reason=reason,
            source=portal.INDEX,
            page=page,
            reported_rows=total,
            unique_site_ids=count,
            unaccounted_rows=max(0, total - count),
        ),
    )
    return page, total, count


def crawl(db, cap=None):
    start = db.execute("SELECT done FROM meta").fetchone()[0]
    client = None
    retries = 0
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
    opts = ap.parse_args()
    if opts.max_pages is not None and opts.max_pages < 1:
        ap.error("Choose a positive page limit")
    with single_writer("directory-lock.sqlite"), contextlib.closing(portal.connect()) as db:
        try:
            crawl(db, opts.max_pages)
        except (OSError, ValueError, sqlite3.Error, KeyboardInterrupt) as exc:
            report(db, "stopped", type(exc).__name__, snapshot=True)
            raise SystemExit(
                type(exc).__name__ + ": check the directory and resume from the saved page"
            ) from None


if __name__ == "__main__":
    main()
