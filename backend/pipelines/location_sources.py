"""Index full numbered addresses, keeping a single piece of evidence per physical pin."""

import sqlite3
from collections import defaultdict
from collections.abc import Iterable

from pipelines.location_keys import Address, parse
from pipelines.location_match import XY, Pin, businesses, pins, published

Index = dict[Address, list[Pin]]


def addresses(db: sqlite3.Connection) -> list[Pin]:
    refs = pins(db, "address")
    if len(refs) != published(db, "address"):
        raise ValueError("Missing address batch")
    return businesses(db) + refs


def index_pins(records: Iterable[Pin]) -> Index:
    seen: set[tuple[Address, XY]] = set()
    index: Index = defaultdict(list)
    for p in records:
        k = parse(p.address)
        if k and (k, p.xy) not in seen:
            index[k].append(p)
            seen.add((k, p.xy))
    return index
