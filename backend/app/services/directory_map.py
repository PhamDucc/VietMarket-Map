"""Use the displayed snapshot for unverified references, retaining registry and review history."""

import sqlite3
from contextlib import closing
from typing import Any

from app.core.datafiles import ready
from app.services.address_parts import fold
from app.services.coverage_index import COVERAGE_INDEX
from app.services.position_audit import NUMBERED
from pipelines.market_expansion import text


def locate_results(items: list[dict[str, Any]]) -> None:
    companies = {r["id"]: r for r in items if r["kind"] == "company"}
    if not companies:
        return
    path = ready(COVERAGE_INDEX)
    if not path.is_file():
        return
    placeholders = ",".join("?" for _ in companies)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for sid, lon, lat, ward, method, source, name, address in db.execute(
            f"select id,lon,lat,ward,method,source,name,address from records where layer!='refinement' and id in ({placeholders})",
            list(companies),
        ):
            r = companies[sid]
            if (
                not r["verified"]
                and r.get("lng") is None
                and r.get("lat") is None
                and method != "V"
                and fold(text(r["name"])) == fold(name or "")
                and fold(text(r.get("address"))) == fold(address or "")
            ):
                r.update(lng=lon, lat=lat, geo_code=ward, method=method, source=source)


def overlay(records: list[dict[str, Any]]) -> None:
    path = ready(COVERAGE_INDEX)
    if not path.is_file():
        return
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        changes = (
            dict(db.execute("select id,distance_m from changes"))
            if db.execute("select 1 from sqlite_master where name='changes'").fetchone()
            else {}
        )
        index = {
            p[0]: p
            for p in db.execute(f"""select id,name,address,lon,lat,ward,method,subtype,{NUMBERED}
            from records where layer in ('base','additional')""")
        }
    for r in records:
        p = index.get(r["site_id"])
        if (
            not p
            or (p[6] == "V") != (r["tier"] == "V")
            or fold(p[1] or "") != fold(text(r["name"]))
            or fold(p[2] or "") != fold(text(r["address"]))
        ):
            continue
        if r.get("longitude") is not None:
            if abs(p[3] - r["longitude"]) > 1e-6 or abs(p[4] - r["latitude"]) > 1e-6:
                continue
        elif r["tier"] != "V" and p[6] != "V":
            r.update(
                longitude=p[3],
                latitude=p[4],
                ward_code=p[5],
                guide_tier=p[6],
                snapshot_note=p[7],
                numbered=bool(p[8]),
                shift_m=changes.get(p[0]),
            )
        if r["tier"] != "V":
            r.update(longitude=p[3], latitude=p[4])
        r["mapped_id"] = p[0]
