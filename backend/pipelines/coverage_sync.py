"""Refresh a provisioned Hanoi coverage index from a consistent, read-only PostGIS view."""

import argparse
import hashlib
import json
import logging
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.core.config import get_settings
from app.repositories.company_index import DIRECTORY, REFERENCES
from app.services.coverage_index import COVERAGE_INDEX
from pipelines.company_coverage import publish, stamp, store
from pipelines.export_company_display import LABELS, PRIORITY
from pipelines.load.common import DATA_DIR
from pipelines.location_confidence import reconcile
from pipelines.location_match import Site

LOG = logging.getLogger(__name__)
INPUTS = (
    "processed/market_expansion.sqlite",
    "raw/hanoi_roads.jsonl.gz",
    "raw/hanoi_addresses.jsonl.gz",
    "raw/hanoi_landmarks.jsonl.gz",
    "raw/hanoi_historic_wards.json",
    "raw/hn_126_danso_2025.geojson",
)
SQL = f"""
WITH d AS MATERIALIZED ({DIRECTORY}), refs AS ({REFERENCES}), points AS (
 SELECT site_id,tier,ward_code,point_geom AS geom,method,source FROM d WHERE point_geom IS NOT NULL
 UNION ALL
 SELECT g.site_id,g.tier,g.ward_code,g.geom,g.method,g.attribution FROM company_guides g JOIN d USING(site_id)
 WHERE d.review='pending' AND NOT d.shadowed AND d.point_geom IS NULL
 UNION ALL
 SELECT site_id,tier,ward_code,geom,method,attribution FROM refs WHERE tier IN ('N','Z','L','T')
), preferred AS (
 SELECT DISTINCT ON (site_id) * FROM points WHERE geom IS NOT NULL AND tier IN
 ('V','A','B','C','I','E','F','G','Q','N','Z','L','T')
 ORDER BY site_id,strpos('{PRIORITY}',tier),ward_code,ST_AsBinary(geom),method,source
)
SELECT d.site_id,d.name,d.address,d.registration_code,d.review,p.tier,p.ward_code,p.method,p.source,
 ST_X(p.geom) AS lon,ST_Y(p.geom) AS lat
FROM d LEFT JOIN preferred p USING(site_id)
WHERE NOT d.shadowed AND d.review<>'rejected' ORDER BY d.site_id
"""
Rows = list[dict[str, Any]]


def read_registry(conn: psycopg.Connection[dict[str, Any]]) -> Rows:
    with conn.transaction():
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout='45s'")
        return conn.execute(SQL).fetchall()


def as_registry(rows: Rows) -> tuple[dict[str, Site], dict[str, dict[str, str]]]:
    sites: dict[str, Site] = {}
    live: dict[str, dict[str, str]] = {}
    for r in rows:
        sid = r["site_id"]
        tier = r["tier"]
        if not sid or not r["name"] or sid in sites or (tier == "V") != (r["review"] == "verified"):
            raise ValueError("Invalid PostGIS site")
        sites[sid] = Site(sid, r["name"], r["address"] or "", (r["registration_code"] or "").replace("-", ""))
        if tier:
            live[sid] = dict(
                site_id=sid,
                ten=r["name"],
                dia_chi=r["address"] or "",
                ma_xa=r["ward_code"],
                kinh_do=str(r["lon"]),
                vi_do=str(r["lat"]),
                lop=tier,
                da_duyet="Có" if tier == "V" else "Không",
                loai_diem=LABELS[tier],
                phuong_phap=r["method"] or "",
                nguon=r["source"] or "",
            )
    return sites, live


def fingerprint(rows: Rows, root: Path) -> str:
    optional = [
        root / "raw" / name
        for name in ("extra_osm.jsonl.gz", "extra_places.jsonl.gz", "gadm41_VNM_3.json.zip")
    ]
    payload = [
        "coverage-222",
        rows,
        [stamp(root / p) for p in INPUTS],
        [stamp(p) if p.exists() else None for p in optional],
    ]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()


def previous(target: Path) -> tuple[dict[str, Any], set[str]]:
    with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        report = json.loads(db.execute("SELECT payload FROM stats").fetchone()[0])
        verified = {r[0] for r in db.execute("SELECT id FROM records WHERE verified=1")}
    if report["version"] != 1 or len(verified) != report["verified"]:
        raise ValueError("Unknown coverage version")
    return report, verified


def guard(report: dict[str, Any], active: int, base: int) -> None:
    if not active or not base or active < report["active"] * 0.90 or base < report["previous"] * 0.90:
        raise ValueError("Possibly incomplete registry; keeping previous snapshot")


def refresh(conn: psycopg.Connection[dict[str, Any]], root: Path, stop: Event | None = None) -> str:
    target = root / "processed" / COVERAGE_INDEX.name
    original = stamp(target)
    old, verified = previous(target)
    rows = read_registry(conn)
    if stop and stop.is_set():
        return "cancelled"
    if not verified <= {r["site_id"] for r in rows if r["tier"] == "V"}:
        raise ValueError("A verified site disappeared or was downgraded; manual review required")
    key = fingerprint(rows, root)
    if old.get("sync", {}).get("fingerprint") == key:
        return "unchanged"
    guard(old, len(rows), sum(bool(r["tier"]) for r in rows))
    if old.get("inputs", {}).get("supplement") and not all(
        (root / "raw" / f).is_file()
        for f in ("extra_osm.jsonl.gz", "extra_places.jsonl.gz", "gadm41_VNM_3.json.zip")
    ):
        return "missing_evidence"
    src = root / INPUTS[0]
    with closing(sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        run = reconcile(root, None, db, registry=as_registry(rows))
    if stop and stop.is_set():
        return "cancelled"
    with TemporaryDirectory(dir=target.parent) as d:
        new = Path(d) / target.name
        with closing(sqlite3.connect(new)) as db:
            sync = dict(fingerprint=key, updated_at=datetime.now(UTC).isoformat())
            report = store(db, run, sync=sync)
        if report["display"] < old["display"] * 0.90 or report["verified"] < old["verified"]:
            raise ValueError("Unexpected coverage loss")
        if (
            fingerprint(read_registry(conn), root) != key
            or (stop and stop.is_set())
            or not publish(new, target, original)
        ):
            return "superseded"
    return "published"


def provision(conn: psycopg.Connection[dict[str, Any]], root: Path = DATA_DIR) -> dict[str, Any]:
    """Dựng company_coverage.sqlite lần đầu từ PostGIS, khi máy chưa có tệp do nhóm bàn giao."""
    target = root / "processed" / COVERAGE_INDEX.name
    if target.exists():
        raise SystemExit("Đã có company_coverage.sqlite, máy chủ tự cập nhật tệp này.")
    rows = read_registry(conn)
    if not rows:
        raise SystemExit("Chưa nạp danh bạ công ty vào database.")
    key = fingerprint(rows, root)
    with closing(sqlite3.connect((root / INPUTS[0]).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        run = reconcile(root, None, db, registry=as_registry(rows))
    with TemporaryDirectory(dir=target.parent) as d:
        new = Path(d) / target.name
        with closing(sqlite3.connect(new)) as db:
            report = store(db, run, sync=dict(fingerprint=key, updated_at=datetime.now(UTC).isoformat()))
        if not publish(new, target, None):
            raise SystemExit("Tệp vừa được tiến trình khác tạo.")
    return report


def sync_once(root: Path = DATA_DIR, stop: Event | None = None) -> str:
    if not all((root / p).is_file() for p in (*INPUTS, "processed/" + COVERAGE_INDEX.name)):
        return "unprovisioned"
    with psycopg.connect(
        get_settings().database_url, autocommit=True, connect_timeout=6, row_factory=dict_row
    ) as conn:
        # Session-level lock released on disconnect, including on exceptions.
        locked = conn.execute("SELECT pg_try_advisory_lock(8386,142) AS ok").fetchone()
        if not locked or not locked["ok"]:
            return "busy"
        return refresh(conn, root, stop)


def watch(stop: Event) -> None:
    while not stop.wait(120):
        try:
            result = sync_once(stop=stop)
            if result == "published":
                LOG.info("Published PostGIS coverage snapshot")
        except Exception as exc:
            LOG.warning("Coverage refresh skipped (%s); keeping last snapshot", type(exc).__name__)
        try:
            from pipelines.coffee_sync import FILES, build

            if (
                not stop.is_set()
                and (DATA_DIR / "processed/coffee.json").is_file()
                and all((DATA_DIR / p).is_file() for p in FILES)
            ):
                from pipelines.coffee_refresh import refresh_outlets

                refresh_outlets(DATA_DIR)
                build()
        except Exception as exc:
            LOG.warning("Coffee update skipped (%s)", type(exc).__name__)


@contextmanager
def automatic_sync():
    if os.getenv("TEST_DATABASE_URL") or os.getenv("VERCEL") or os.getenv("COVERAGE_AUTO_SYNC", "1") == "0":
        yield
        return
    stop = Event()
    worker = Thread(target=watch, args=(stop,), name="coverage-sync", daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join(timeout=5)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--provision", action="store_true", help="dựng tệp lần đầu khi máy chưa có")
    if not cli.parse_args().provision:
        print(sync_once())
        return
    with psycopg.connect(get_settings().database_url, autocommit=True, row_factory=dict_row) as conn:
        report = provision(conn)
    print({k: report[k] for k in ("active", "previous", "display", "new", "upgrades", "verified", "methods")})


if __name__ == "__main__":
    main()
