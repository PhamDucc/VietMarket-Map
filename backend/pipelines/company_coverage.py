"""Produce an atomic, read-only coverage snapshot. No changes to PostGIS or the source SQLite."""

import argparse
import json
import os
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from app.services.coverage_index import COVERAGE_INDEX, VIEWS
from app.services.expansion import fold
from pipelines.coverage_split import partition
from pipelines.enrich_directory import COARSE
from pipelines.load.common import DATA_DIR
from pipelines.location_confidence import METHODS, Run, baseline, reconcile
from pipelines.market_expansion import text

# Nhật ký để trong bộ nhớ: SQLite không tạo được tệp -journal trên thư mục Docker gắn từ Windows.
# Tệp luôn dựng ở chỗ tạm rồi mới thay vào nên không mất an toàn.
SCHEMA = """
PRAGMA journal_mode=MEMORY;
CREATE TABLE records(
  layer TEXT NOT NULL, id TEXT NOT NULL, name TEXT, address TEXT, ward TEXT, ward_name TEXT,
  lon REAL,lat REAL,score REAL,method TEXT,subtype TEXT,source TEXT,license TEXT,observed TEXT,batch INT,
  source_id TEXT,reference_name TEXT,reference_address TEXT,category TEXT,search TEXT,
  verified INTEGER CHECK(verified in (0,1) AND (verified=0 OR (layer='base' AND method='V'))),
  evidence TEXT,PRIMARY KEY(layer,id)
);
CREATE UNIQUE INDEX one_display_per_site ON records(id) WHERE layer!='refinement';
CREATE INDEX by_ward ON records(ward,layer);
CREATE TABLE held(id TEXT PRIMARY KEY,reason TEXT,evidence TEXT);
CREATE TABLE decisions(id TEXT PRIMARY KEY,reason TEXT,action TEXT,target TEXT,evidence TEXT);
CREATE TABLE changes(id TEXT PRIMARY KEY,old_method TEXT,lon REAL,lat REAL,source_id TEXT,distance_m REAL);
CREATE TABLE stats(payload TEXT);
"""


def store(db: sqlite3.Connection, run: Run, *, sync: dict[str, str] | None = None) -> dict[str, Any]:
    db.executescript(SCHEMA)
    if (
        run.new.keys() & run.live.keys()
        or not run.upgrades.keys() <= run.live.keys()
        or run.held.keys() & (run.new.keys() | run.upgrades.keys())
    ):
        raise ValueError("Overlapping display groups")
    for layer, ids in [
        ("base", sorted(run.live)),
        ("additional", sorted(run.new)),
        ("refinement", sorted(run.upgrades)),
    ]:
        for sid in ids:
            site = run.sites[sid]
            old = run.live.get(sid)
            match = (
                run.new.get(sid)
                if not old
                else (run.upgrades[sid] if layer == "refinement" else run.preferred.get(sid))
            )
            if match:
                pin = match.pin
                method = match.method
                label = METHODS[method]
                evidence = match.evidence
            else:
                if old is None:
                    raise ValueError("Missing reference")
                pin = baseline(old)
                method = old["lop"]
                label = old["loai_diem"] + " · " + old["phuong_phap"]
                evidence = (sid,)
            vals = (
                layer,
                sid,
                text(site.name),
                text(site.address),
                pin.ward,
                run.geo.names[pin.ward],
                *pin.xy,
                match.score if match else None,
                method,
                label,
                pin.source,
                pin.license,
                pin.observed,
                pin.batch,
                pin.rid,
                text(pin.name) if match else "",
                text(pin.address) if match else "",
                pin.layer,
                fold(
                    " ".join(
                        [
                            sid,
                            text(site.name),
                            text(site.address),
                            text(pin.name),
                            text(pin.address),
                            run.geo.names[pin.ward],
                        ]
                    )
                ),
                int(method == "V" and layer == "base"),
                json.dumps(evidence),
            )
            db.execute("INSERT INTO records VALUES(" + ",".join("?" * len(vals)) + ")", vals)
    db.executemany(
        "INSERT INTO held VALUES(?,?,?)",
        [(sid, reason, json.dumps(refs)) for sid, (reason, refs) in run.held.items()],
    )
    db.executemany(
        "INSERT INTO changes VALUES(?,?,?,?,?,?)",
        [
            (sid, method, *p.xy, p.rid, run.checks[sid]["distance_m"])
            for sid, (p, method) in run.original.items()
        ],
    )
    previous_wards = Counter(v["ma_xa"] for v in run.live.values())
    db.executemany(
        "INSERT INTO decisions VALUES(?,?,?,?,?)",
        [(sid, d.reason, d.action, d.target, json.dumps(d.evidence)) for sid, d in run.audit.items()],
    )
    extra = Counter(v.pin.ward for v in run.new.values())
    counts = dict(
        coverage=len(run.live) + len(run.new), additional=len(run.new), refinement=len(run.upgrades)
    )
    counts["consensus"] = sum(m.method == "consensus" for m in run.new.values())
    counts["proximity"] = sum(
        m.method in COARSE | {"village", "corridor", "bracket", "nearby", "junction"}
        for m in run.new.values()
    )
    positions = db.execute(
        "SELECT count(*) FROM (SELECT DISTINCT lon,lat FROM records WHERE layer!='refinement')"
    ).fetchone()[0]
    report = dict(
        version=1,
        active=len(run.sites),
        before=run.before,
        partition=partition(run),
        improved=len(run.original),
        improvement_actions=Counter(r["action"] for r in run.checks.values()),
        original_methods=Counter(method for _, method in run.original.values()),
        previous=len(run.live),
        display=counts["coverage"],
        positions=positions,
        new_positions=len({v.pin.xy for v in run.new.values()}),
        verified=sum(r["lop"] == "V" for r in run.live.values()),
        new=counts["additional"],
        upgrades=counts["refinement"],
        review=dict(total=len(run.audit), actions=Counter(d.action for d in run.audit.values())),
        views=[dict(key=k, label=v, total=counts[k], points=counts[k]) for k, v in VIEWS.items()],
        inputs=run.inputs,
        methods=Counter(m.method for m in run.new.values()),
        by_source=Counter(m.pin.layer for m in run.new.values()),
        held=Counter(v[0] for sid, v in run.held.items() if sid not in run.live),
        wards=[
            dict(code=k, name=v, before=previous_wards[k], added=extra[k])
            for k, v in sorted(run.geo.names.items())
        ],
    )
    if sync:
        report["sync"] = sync
    db.execute("INSERT INTO stats VALUES(?)", (json.dumps(report, ensure_ascii=False),))
    db.commit()
    if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
        raise ValueError("Broken coverage file")
    return report


def stamp(path: Path) -> tuple[int, int]:
    s = path.stat()
    return s.st_mtime_ns, s.st_size


def publish(path: Path, target: Path, expected: tuple[int, int] | None) -> bool:
    # Coordinate CLI and worker across processes. SQLite releases the lock even on a crash.
    with closing(sqlite3.connect(target.with_suffix(".lock.sqlite"), timeout=2)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        if (stamp(target) if target.exists() else None) != expected:
            return False
        os.replace(path, target)
        return True


def build(display: Path, *, apply: bool = False, root: Path = DATA_DIR) -> dict[str, Any]:
    src = root / "processed/market_expansion.sqlite"
    target = src.with_name(COVERAGE_INDEX.name)
    expected = stamp(target) if target.exists() else None
    with closing(sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        run = reconcile(root, display, db)
    with TemporaryDirectory(dir=target.parent) as temp:
        path = Path(temp) / "new.sqlite"
        with closing(sqlite3.connect(path)) as output:
            report = store(output, run)
        if apply and not publish(path, target, expected):
            raise RuntimeError("Coverage changed during rebuild; preserving latest snapshot")
    return report


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--display", required=True, type=Path)
    cli.add_argument("--apply", action="store_true")
    args = cli.parse_args()
    results = build(args.display, apply=args.apply)
    print(json.dumps({k: v for k, v in results.items() if k not in ("wards", "views")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
