"""Reject broken source indices before publishing any result."""

import sqlite3


def audit(db: sqlite3.Connection) -> dict[str, int]:
    n, ids, xy = db.execute(
        "select count(*),count(distinct id),count(case when lon between 105 and 107 and lat between 20 and 22 then 1 end) from records"
    ).fetchone()
    if n != ids or n != xy or not n or db.execute("pragma quick_check").fetchone()[0] != "ok":
        raise ValueError("Invalid outlet index")
    return dict(
        records=n,
        positions=db.execute("select count(*) from (select distinct lon,lat from records)").fetchone()[0],
    )
