"""Build an independent, atomic business index from the local source snapshots."""

import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from app.services.expansion import fold
from app.services.outlet_pressure import pressure
from pipelines.company_coverage import publish, stamp
from pipelines.load.common import DATA_DIR
from pipelines.location_match import read
from pipelines.outlet_dedup import dedup
from pipelines.outlet_food import food_label
from pipelines.outlet_input import observations
from pipelines.outlet_links import candidates
from pipelines.outlet_retail import retail_label
from pipelines.outlet_types import kind


def build(root: Path = DATA_DIR):
    folder = root / "processed"
    target = folder / "outlets.sqlite"
    expected = stamp(target) if target.exists() else None
    sources = [folder / "company_coverage.sqlite", folder / "market_expansion.sqlite"]
    stamps = [stamp(p) for p in sources]
    with TemporaryDirectory(dir=folder) as temp:
        path = Path(temp) / target.name
        with closing(sqlite3.connect(path.as_uri(), uri=True)) as db:
            for schema, src in zip(("directory", "market"), sources, strict=True):
                db.execute(f"ATTACH DATABASE ? AS {schema}", (src.resolve().as_uri() + "?mode=ro",))
            db.execute("BEGIN")
            raw = observations(db, ("food", "retail", "business"))
            mapped = {r["id"] for r in raw if r["layer"] in ("base", "additional")}
            repeat = {r[0] for r in db.execute("select id from directory.decisions where action='repeat'")}
            wards = json.loads(db.execute("select payload from directory.stats").fetchone()[0])["wards"]
            unmapped, links = candidates(root, raw, mapped, repeat)
            directory = root / "exports/hanoi/danh_ba_tong_hop.csv"
            if directory.is_file():
                registrations = {s["site_id"]: s for s in read(directory)}
                for r in raw:
                    original = registrations.get(r["id"])
                    if original and original["ten"] == r["name"] and original["dia_chi"] == r["address"]:
                        r["registration"] = original["ma_so"]
            keep, aliases = dedup(raw)
            db.execute("create table aliases(original text primary key, representative text)")
            db.executemany("insert into aliases values(?,?)", aliases)
            db.execute("create table suggestions(site_id text primary key,poi_id text,reason text)")
            db.executemany("insert into suggestions values(?,?,?)", links)
            db.execute(
                """create table records(id text primary key,batch int,layer text,category text,subtype text,name text,address text,ward text,ward_name text,lon real,lat real,score real,method text,source text,license text,observed text,source_id text,verified int,search text,sector text)"""
            )
            counts: Counter[tuple[str, str]] = Counter()
            for r in keep:
                sector = r["layer"] if r["layer"] in {"food", "retail"} else "business"
                label = (
                    food_label(r["subtype"])
                    if sector == "food"
                    else retail_label(r["category"])
                    if sector == "retail"
                    else kind(r)
                )
                r["subtype"] = label + " · " + (r["subtype"] or "")
                r["search"] += " " + fold(r["subtype"])
                r["sector"] = sector
                counts[r["ward"], sector] += 1
            db.executemany(
                """insert into records values(:id,:batch,:layer,:category,:subtype,:name,:address,:ward,:ward_name,:lon,:lat,:score,:method,:source,:license,:observed,:source_id,:verified,:search,:sector)""",
                keep,
            )
            db.execute("create index by_area on records(ward,sector)")
            db.execute("create index by_location on records(lon,lat)")
            rows = pressure(
                [
                    dict(
                        code=w["code"],
                        name=w["name"],
                        food=counts[w["code"], "food"],
                        retail=counts[w["code"], "retail"],
                        business=counts[w["code"], "business"],
                    )
                    for w in wards
                ]
            )
            total = len(keep)
            assert len(aliases) + total == len(raw)
            report = dict(
                total=total,
                inputs=len(raw),
                merged=len(aliases),
                positions=len({(r["lon"], r["lat"]) for r in keep}),
                wards=rows,
                unmapped=unmapped,
                candidates=len(links),
                sectors=Counter(r["sector"] for r in keep),
            )
            db.execute("create table stats(payload text)")
            db.execute("insert into stats values(?)", (json.dumps(report, ensure_ascii=False),))
            db.commit()
            if db.execute("pragma integrity_check").fetchone()[0] != "ok":
                raise ValueError("Invalid index")
        if stamps != [stamp(p) for p in sources] or not publish(path, target, expected):
            raise RuntimeError("Sources changed")
    return report


if __name__ == "__main__":
    print({k: v for k, v in build().items() if k != "wards"})
