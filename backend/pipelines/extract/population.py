"""Đọc file CSV dân số nhập tay từ nguồn công bố (cột: geo_code, name, population, period, source_note)."""

import csv
from collections.abc import Iterator
from pathlib import Path
from typing import Any


def parse_population(raw: str | None) -> int | None:
    """'74.516' hoặc '74,516' -> 74516; ô trống -> None."""
    s = (raw or "").replace(",", "").replace(".", "").strip()
    return int(s) if s else None


def read_csv(path: Path) -> Iterator[dict[str, Any]]:
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            row["population"] = parse_population(row.get("population"))
            yield row
