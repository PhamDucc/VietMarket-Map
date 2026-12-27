"""Only non-listing spatial categories. Never treat repeated place pins as independent votes."""

import sqlite3
from collections import Counter

from pipelines.location_match import Pin, pins, published
from pipelines.location_sources import addresses

LAYERS = ("food", "retail", "education", "health", "offices", "residential", "access")


def catalogue(db: sqlite3.Connection) -> tuple[list[Pin], dict[str, int]]:
    data = addresses(db)
    extra = [p for key in LAYERS for p in pins(db, key)]
    if len(extra) != sum(published(db, key) for key in LAYERS):
        raise ValueError("Missing POI batch")
    data.extend(extra)
    if len({p.rid for p in data}) != len(data):
        raise ValueError("Repeated input identifier")
    return data, dict(Counter(p.layer for p in data))
