"""Build optional ward suggestions locally. Reject splits and repeated historical names."""

import json
from collections import Counter
from pathlib import Path
from typing import Any

import shapely as sh
from shapely.geometry import shape

from pipelines.load.common import DATA_DIR


def build(old: list[list[Any]], current: list[dict[str, Any]]) -> dict[str, str]:
    names = Counter(r[0] for r in old)
    polygons = [shape(f["geometry"]) for f in current]
    tree = sh.STRtree(polygons)
    result = {}
    for name, _, wkt in old:
        if names[name] != 1:
            continue
        geom = sh.from_wkt(wkt)
        if not geom.is_valid or geom.area <= 0:
            continue
        # Conservative overlap screen, not a legal crosswalk or an area estimate.
        hits = [(i, geom.intersection(polygons[i]).area / geom.area) for i in tree.query(geom)]
        accepted = [i for i, fraction in hits if fraction >= 0.99]
        if len(accepted) == 1 and sum(r > 0.01 for _, r in hits) == 1:
            result[name] = current[accepted[0]]["properties"]["ma_xa"]
    return result


def write(data: Path) -> None:
    raw = data / "raw"
    old = json.loads((raw / "hanoi_historic_wards.json").read_text("utf-8"))
    current = json.loads((raw / "hn_126_danso_2025.geojson").read_text("utf-8-sig"))["features"]
    result = build(old, current)
    if not result:
        raise ValueError("No matches in Hanoi crosswalk")
    target = data / "exports/hanoi/ward_crosswalk.json"
    payload = {
        "version": "VN-2025",
        "source": "© OpenStreetMap contributors, ODbL / VN-2025",
        "suggestions": result,
    }
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(target)
    print("Historic ward suggestions:", len(result))


if __name__ == "__main__":
    write(DATA_DIR)
