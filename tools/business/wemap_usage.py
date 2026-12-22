"""Inspect local WeMap request observations. No network, API key or file writes in the CLI."""

import argparse
import datetime as dt
import json
import math
import re
import sqlite3
import time
from contextlib import closing
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import unquote, unquote_plus

TABLE = """CREATE TABLE IF NOT EXISTS wemap_usage (
    id INTEGER PRIMARY KEY, started_utc TEXT NOT NULL, http_status INTEGER,
    rate_limit INTEGER, remaining INTEGER, reset_raw INTEGER, retry_after_s INTEGER
)"""
FIELDS = ("started_utc", "http_status", "rate_limit", "remaining", "reset_raw", "retry_after_s")


def echoes(value, token):
    """Reject echoed credentials before caching decoded JSON, including URL query values."""
    if not token:
        return False
    if isinstance(value, str):
        return token in value or token in unquote(value) or token in unquote_plus(value)
    if isinstance(value, dict):
        return any(echoes(k, token) or echoes(v, token) for k, v in value.items())
    if isinstance(value, list):
        return any(echoes(v, token) for v in value)
    return token in str(value)


def retry_seconds(text):
    if re.fullmatch(r"[0-9]{1,9}", text):
        return int(text)
    if not text.isascii() or len(text) > 64:
        return None
    try:
        end = parsedate_to_datetime(text)
        if end.tzinfo is None:
            return None
        return max(0, math.ceil(end.timestamp() - time.time()))
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def numbers(headers, token):
    """Only retain simple integer counters, never response text, URLs, or credentials."""
    values = {}
    for name, raw in (headers or {}).items():
        name = name.lower()
        if not name.startswith(("ratelimit-", "x-ratelimit-")) and name != "retry-after":
            continue
        value = str(raw).strip()
        if echoes(value, token):
            continue
        if name == "retry-after":
            delay = retry_seconds(value)
            if delay is not None:
                values.setdefault(name, set()).add(delay)
        elif re.fullmatch("[0-9]{1,15}", value):
            values.setdefault(name, set()).add(int(value))

    def single(name):
        choices = values.get(name, set())
        return next(iter(choices)) if len(choices) == 1 else None

    # Do not mix two rate windows. If either says zero, stop this run.
    for prefix in ("ratelimit-", "x-ratelimit-"):
        if 0 in values.get(prefix + "remaining", ()):
            return single(prefix + "limit"), 0, single(prefix + "reset"), single("retry-after")
    for prefix in ("ratelimit-", "x-ratelimit-"):
        left = single(prefix + "remaining")
        if left is not None:
            cap = single(prefix + "limit")
            if cap is None or left <= cap:
                return cap, left, single(prefix + "reset"), single("retry-after")
    return None, None, None, single("retry-after")


def start(db):
    """Commit before dispatch so a timeout or interrupted call still counts locally."""
    with db:
        db.execute(TABLE)
        stamp = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
        return db.execute("INSERT INTO wemap_usage(started_utc) VALUES(?)", (stamp,)).lastrowid


def observe(db, request_id, status, headers, token):
    counters = numbers(headers, token)
    with db:
        db.execute(
            """UPDATE wemap_usage SET http_status=?,rate_limit=?,remaining=?,reset_raw=?,retry_after_s=?
               WHERE id=?""",
            (status, *counters, request_id),
        )
        remaining, delay = counters[1], counters[3]
        if status == 429 or remaining == 0 or (status == 503 and delay is not None):
            # The reset header may be an epoch or a duration. Only Retry-After defines a delay.
            until = time.time() + (delay if delay is not None else 60)
            db.execute(
                """INSERT INTO hold(id,until_ts) VALUES(1,?)
                         ON CONFLICT(id) DO UPDATE SET until_ts=max(hold.until_ts,excluded.until_ts)""",
                (until,),
            )
    return remaining


def latest(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='wemap_usage'").fetchone():
        return None
    row = db.execute(
        "SELECT started_utc,http_status,rate_limit,remaining,reset_raw,retry_after_s FROM wemap_usage ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return dict(zip(FIELDS, row, strict=True)) if row else None


def legacy_batches(folder):
    """The two original batch files predate the observation table. Ignore copied status files."""
    seen = set()
    for name in ("first_attempts.json", "wemap_status.json"):
        file = folder / name
        if not file.exists():
            continue
        data = json.loads(file.read_text("utf-8-sig"))
        if data.get("usage_tracking"):
            continue
        stamp = data.get("updated_utc")
        attempts, limit = data.get("attempts"), data.get("limit")
        if not isinstance(stamp, str) or not all(
            type(n) is int and 0 <= n <= 100000 for n in (attempts, limit)
        ):
            continue
        stamp = dt.datetime.fromisoformat(stamp).isoformat()
        if stamp not in seen and 0 < attempts <= limit:
            seen.add(stamp)
            yield dict(updated_utc=stamp, attempts=attempts, local_limit=limit)


def archive_legacy(db):
    """Preserve pre-monitor batch counts before the worker replaces its status file."""
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS wemap_legacy(
            updated_utc TEXT PRIMARY KEY,attempts INTEGER,local_limit INTEGER)""")
        db.executemany(
            "INSERT OR IGNORE INTO wemap_legacy VALUES(?,?,?)",
            [(r["updated_utc"], r["attempts"], r["local_limit"]) for r in legacy_batches(Path("."))],
        )


def inspect(folder):
    path = folder / "tra_cuu.sqlite"
    if not path.is_file():
        raise FileNotFoundError("Không có bộ nhớ đệm tra_cuu.sqlite trong thư mục này.")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        cached, matched = db.execute(
            "SELECT count(*),count(*) FILTER (WHERE matches<>'[]') FROM cache"
        ).fetchone()
        last = latest(db)
        tracked = db.execute("SELECT count(*) FROM wemap_usage").fetchone()[0] if last else 0
        archive = {r["updated_utc"]: r for r in legacy_batches(folder)}
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='wemap_legacy'").fetchone():
            for stamp, n, limit in db.execute("SELECT updated_utc,attempts,local_limit FROM wemap_legacy"):
                archive[stamp] = dict(updated_utc=stamp, attempts=n, local_limit=limit)
        batches = [archive[k] for k in sorted(archive)]
        return dict(
            local_attempts_observed=tracked + sum(b["attempts"] for b in batches),
            legacy_batches=batches,
            tracked_attempts=tracked,
            cached_addresses=cached,
            addresses_with_candidates=matched,
            last_observation=last,
            account_quota_remaining=None,
            note="Chỉ tính các lần thử có nhật ký trong thư mục này. Hạn mức tài khoản và số lượt bị trừ chưa xác định. Các bộ đếm từ phản hồi chỉ phản ánh thời điểm và cửa sổ giới hạn của lần gọi đó.",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("."))
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.folder), ensure_ascii=False, indent=2))
    except (OSError, sqlite3.Error, ValueError, AttributeError):
        parser.exit(1, "Không đọc được nhật ký. Kiểm tra thư mục cache và định dạng trạng thái.\n")
