"""Rebuild the independent coffee study only after a consistent source read."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from pipelines.coffee_audit import audit
from pipelines.coffee_confidence import explain
from pipelines.coffee_grid import grid
from pipelines.coffee_holdout import validate
from pipelines.coffee_input import collect
from pipelines.coffee_match import reconcile
from pipelines.coffee_matrix import matrix
from pipelines.coffee_score import score
from pipelines.company_coverage import publish, stamp
from pipelines.load.common import DATA_DIR

FILES = (
    "processed/market_expansion.sqlite",
    "processed/outlets.sqlite",
    "raw/hanoi_pois.jsonl.gz",
    "raw/hn_126_danso_2025.geojson",
    "exports/hanoi/ma_tran_126.csv",
    "exports/hanoi/luoi_250m.geojson",
    "exports/hanoi/mau_chuoi.geojson",
    "exports/hanoi/doi_chieu_chuoi.json",
    "raw/hanoi_historic_wards.json",
)


def build(root: Path = DATA_DIR, force: bool = False):
    target = root / "processed/coffee.json"
    expected = stamp(target) if target.exists() else None
    inputs = [list(stamp(root / f)) for f in FILES]
    if expected and not force and json.loads(target.read_text("utf8")).get("inputs") == inputs:
        return "unchanged"
    with closing(sqlite3.connect((root / FILES[1]).resolve().as_uri() + "?mode=ro", uri=True)) as con:
        checks = audit(con)
    with closing(sqlite3.connect((root / FILES[0]).resolve().as_uri() + "?mode=ro", uri=True)) as con:
        points, anchors = collect(root, con)
    index, aliases, near = reconcile(points)
    wards, stability = matrix(root, index, points, set(near))
    cells = explain(score(grid(root, anchors)))
    summary = dict(
        total=sum(r["count"] for r in wards),
        merged=len(aliases),
        uncertain=len(near),
        covered=sum(bool(r["count"]) for r in wards),
        raw=sum(r["raw"] for r in wards),
        osm=len(points) - sum(r["raw"] for r in wards),
    )
    if summary["total"] + len(aliases) != len(points) or not summary["raw"] or not summary["osm"]:
        raise ValueError("Invalid inputs")
    report = dict(
        inputs=inputs,
        audit=checks,
        summary=summary,
        wards=wards,
        stability=stability,
        cells=cells,
        holdout=validate(root, cells),
        aliases=aliases,
        near=near,
        points=index,
    )
    with TemporaryDirectory(dir=target.parent) as tmp:
        path = Path(tmp) / target.name
        path.write_text(
            json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf8"
        )
        if inputs != [list(stamp(root / f)) for f in FILES] or not publish(path, target, expected):
            raise ValueError("Inputs changed")
    return summary, report["holdout"], stability["stable_count"]


if __name__ == "__main__":
    print(build(force=True))
