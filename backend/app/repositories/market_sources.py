"""Lọc thị trường mở rộng theo nguồn và năm nguồn ghi nhận (SQLite, bảng records của ba chỉ mục)."""

import sqlite3
from typing import Any

UNDATED = "none"
_TEXT = "ifnull(source,'')"
_YEAR = "substr(ifnull(observed,''),1,4)"
# Một bản ghi gộp có thể thuộc nhiều nguồn. Kết quả WeMap Search dùng dữ liệu OSM nên khớp cả hai.
SOURCES = {
    "overture": ("Overture Maps", f"{_TEXT} LIKE '%Overture%'"),
    "osm": ("OpenStreetMap", f"{_TEXT} LIKE '%OpenStreetMap%'"),
    "wemap": ("WeMap Search", f"{_TEXT} LIKE '%WeMap%'"),
}
_KNOWN = " OR ".join(sql for _, sql in SOURCES.values())
SOURCES["other"] = ("Nguồn khác", f"NOT ({_KNOWN})")


def conditions(source: str, year: str) -> tuple[list[str], list[Any]]:
    terms, args = [], []
    if source:
        terms.append(f"({SOURCES[source][1]})")
    if year:
        terms.append(f"{_YEAR}=?")
        args.append("" if year == UNDATED else year)
    return terms, args


def facets(
    db: sqlite3.Connection, terms: list[str], args: list[Any], source: str = "", year: str = ""
) -> dict[str, list[dict[str, Any]]]:
    """Nguồn và năm có trong một lớp, kèm số bản ghi.

    Nguồn đếm trong năm đang chọn, năm đếm trong nguồn đang chọn, nên không lựa chọn nào ra kết quả rỗng.
    """
    by_year, year_args = conditions("", year)
    by_source, _ = conditions(source, "")
    counts = ",".join(f"total({sql})" for _, sql in SOURCES.values())
    row = db.execute(
        f"SELECT {counts} FROM records WHERE {' AND '.join(terms + by_year)}", args + year_args
    ).fetchone()
    years = db.execute(
        f"SELECT {_YEAR} AS y,count(*) FROM records WHERE {' AND '.join(terms + by_source)} GROUP BY y ORDER BY y DESC",
        args,
    ).fetchall()
    return {
        "sources": [
            {"key": key, "label": label, "count": int(n)}
            for (key, (label, _)), n in zip(SOURCES.items(), row, strict=True)
            if n
        ],
        "years": [{"key": y or UNDATED, "label": y or "Không ghi năm", "count": n} for y, n in years],
    }
