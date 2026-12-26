"""Read a consistent copy of the mapped directory and selected POI layers."""

import sqlite3
from typing import Any

Row = dict[str, Any]


def observations(db: sqlite3.Connection, layers: tuple[str, ...]) -> list[Row]:
    db.row_factory = sqlite3.Row
    fields = "id,batch,layer,category,subtype,name,address,ward,ward_name,lon,lat,score,method,source,license,observed,source_id,verified,search"
    rows = [
        dict(r)
        for r in db.execute(
            f"SELECT {fields} FROM directory.records WHERE layer!='refinement' ORDER BY verified DESC,id"
        )
    ]
    for layer in layers:
        rows.extend(
            dict(r)
            for r in db.execute(
                f"SELECT {fields} FROM market.records WHERE layer=? AND lon IS NOT NULL AND lat IS NOT NULL ORDER BY score DESC,id",
                (layer,),
            )
        )
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Ambiguous IDs")
    return rows
