"""Read-only overlays for offline WeMap and concurrent spatial market studies."""

import gzip
import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.datafiles import ready
from app.services.coffee_cache import snapshot
from app.services.supply import Source, businesses, cafes
from pipelines.load.common import DATA_DIR


@lru_cache(maxsize=2)
def entrances(path: Path, stamp: int, size: int):
    groups: dict[tuple[str, float, float, str], set[str]] = defaultdict(set)
    with gzip.open(path, "rt", encoding="utf8") as stream:
        for r in map(json.loads, stream):
            if r["method"] == "lane_entrance":
                groups[(r["ward_code"], r["lon"], r["lat"], r["label"])].add(r["site_id"])
    return groups


def overlay_data(layer: str, source: Source, ward: str) -> dict[str, Any]:
    rows = []
    if layer == "alleys":
        path = ready(DATA_DIR / "exports/hanoi/company_guides.jsonl.gz")
        if not path.is_file():
            return {"available": False, "points": []}
        stat = path.stat()
        index = businesses()
        for (code, x, y, name), ids in entrances(path, stat.st_mtime_ns, stat.st_size).items():
            if ward and code != ward:
                continue
            # Compare actual distances in a local Hanoi planar approximation, not angular buffers.
            nearby = None
            if index:
                tree = index[1]
                import shapely as sh

                candidates = tree.query(sh.box(x - 0.001, y - 0.001, x + 0.001, y + 0.001))
                nearby = sum(
                    1
                    for j in candidates
                    if ((tree.geometries[j].x - x) * 103960) ** 2 + ((tree.geometries[j].y - y) * 110720) ** 2
                    <= 100**2
                )
            rows.append([x, y, name, code, len(ids), nearby])
    else:
        near = set(snapshot()["near"])
        for code, points in cafes(source).items():
            if not ward or code == ward:
                rows.extend(
                    [p["x"], p["y"], p["name"] or "Cà phê", code, p["id"] in near, p["source"]]
                    for p in points
                )
    return {"available": True, "points": rows}
