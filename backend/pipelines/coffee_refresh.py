import json
import sqlite3
from contextlib import closing

from pipelines.company_coverage import stamp
from pipelines.outlet_index import build


def refresh_outlets(root):
    folder = root / "processed"
    sources = [folder / "company_coverage.sqlite", folder / "market_expansion.sqlite"]
    if not all(p.exists() for p in [*sources, root / "exports/hanoi/danh_ba_tong_hop.csv"]):
        return
    with closing(
        sqlite3.connect((folder / "outlets.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        previous = json.loads(db.execute("SELECT payload FROM stats").fetchone()[0])
    if previous.get("source_stamps") != [list(stamp(p)) for p in sources]:
        build(root)
