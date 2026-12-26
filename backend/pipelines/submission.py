"""Bootstrap only the dedicated, isolated grading database. Never reset another DB."""

import os
import shutil
import sys
from pathlib import Path
from subprocess import run

import psycopg

STEPS = [
    ("admin", "--apply"),
    ("hanoi_import",),
    ("companies", "danh_ba_tong_hop.csv", "--approved", "da_duyet.geojson", "--apply"),
    ("candidates", "osm", "doi_chieu_osm.csv", "--replace-sites"),
    ("company_map", "company_map.jsonl.gz", "--apply"),
    ("company_map", "company_extension.jsonl.gz", "--extension", "--apply"),
    ("company_guides", "company_guides.jsonl.gz", "--apply"),
    ("company_references", "--apply"),
    ("secondary",),
]


def cache_snapshot(source: Path, target: Path):
    """Avoid repeated random SQLite reads across the Windows Docker file share."""
    target.mkdir(parents=True, exist_ok=True)
    for name in (
        "coffee.json",
        "outlets.sqlite",
        "company_coverage.sqlite",
        "market_expansion.sqlite",
        "alley_audit.json",
    ):
        if not (source / name).is_file():
            raise RuntimeError("Missing data/processed/" + name)
        src, dst = source / name, target / name
        if (
            dst.is_file()
            and dst.stat().st_size == src.stat().st_size
            and dst.stat().st_mtime_ns == src.stat().st_mtime_ns
        ):
            continue
        temp = target / (name + ".part")
        shutil.copy2(src, temp)
        temp.replace(target / name)


def main():
    url = os.environ["DATABASE_URL"]
    if url != "postgresql://vmm@/hanoi_submission?host=/var/run/postgresql":
        raise RuntimeError("Use compose.submit.yml only")
    folder = Path("/data/exports/hanoi")
    required = [folder / arg for _, *args in STEPS for arg in args if not arg.startswith("--") and "." in arg]
    required.extend(
        Path("/data/raw") / name
        for name in (
            "vn_34.geojson",
            "hn_126_danso_2025.geojson",
            "hanoi_network.npz",
            "hanoi_pois.jsonl.gz",
            "hanoi_roads.jsonl.gz",
            "hanoi_osm.json",
        )
    )
    for path in required:
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"Missing or empty input: {path}")
    cache_snapshot(Path("/snapshot"), Path("/data/processed"))
    with psycopg.connect(url, autocommit=True) as db:
        db.execute("SELECT pg_advisory_lock(179,1)")
        run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
        db.execute("CREATE TABLE IF NOT EXISTS submission_steps(step text primary key)")
        for i, (module, *params) in enumerate(STEPS, 1):
            key = f"{i}-{module}"
            if db.execute("SELECT 1 FROM submission_steps WHERE step=%s", (key,)).fetchone():
                continue
            print("Hanoi", i, len(STEPS), module, flush=True)
            args = [str(folder / a) if a.endswith((".csv", ".geojson", ".gz")) else a for a in params]
            run([sys.executable, "-m", "pipelines." + module, *args], check=True)
            db.execute("INSERT INTO submission_steps VALUES (%s)", (key,))
    os.execv(
        sys.executable,
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
    )


if __name__ == "__main__":
    main()
