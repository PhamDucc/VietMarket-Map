"""Build a compact, directional graph from the same local PBF as Hanoi POIs.

Only the builder needs pyosmium. The backend reads numeric arrays without pickle.
"""

import argparse
import gzip
import json
from array import array
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import numpy as np
import shapely as sh

from pipelines.hanoi_extract import city_shape
from pipelines.load.common import RAW_DIR

WALK = {"footway", "pedestrian", "path", "steps", "cycleway", "track"}
MOTOR = {
    "primary",
    "secondary",
    "tertiary",
    "residential",
    "unclassified",
    "service",
    "living_street",
    "road",
}
ALLOW = {"yes", "designated", "permissive", "official"}
BLOCKED = {
    "no",
    "private",
    "restricted",
    "customers",
    "delivery",
    "agricultural",
    "forestry",
    "destination",
    "permit",
}


def passable(tags: dict[str, str], walk: bool) -> bool:
    keys = ("foot", "access") if walk else ("motorcycle", "motor_vehicle", "vehicle", "access")
    flag = next((tags[k] for k in keys if k in tags), None)
    if flag and flag not in ALLOW:
        return False
    if flag in ALLOW:
        return True
    barrier = tags.get("barrier")
    return (
        not barrier
        or barrier == "no"
        or (walk and barrier in {"bollard", "cycle_barrier", "kerb", "entrance"})
    )


def speeds(tags: dict[str, str], walk: bool) -> tuple[int, int]:
    kind = tags.get("highway", "").removesuffix("_link")
    if (
        not passable(tags, walk)
        or tags.get("area") == "yes"
        or tags.get("service") in {"driveway", "parking_aisle", "emergency_access"}
    ):
        return 0, 0
    if walk:
        if (
            kind not in MOTOR | WALK
            or (kind == "cycleway" and tags.get("foot") not in ALLOW)
            or tags.get("sidewalk") == "separate"
            and tags.get("foot") not in ALLOW
        ):
            return 0, 0
        speed = 3 if kind == "steps" else 5
        direction = tags.get("oneway:foot", "no")
        mode = "foot"
    else:
        if kind not in MOTOR and not (kind == "track" and tags.get("motorcycle") in ALLOW):
            return 0, 0
        speed = (
            10
            if kind in {"service", "living_street", "track"}
            else 15
            if kind in {"residential", "road", "unclassified"}
            else 20
        )
        limit = tags.get("maxspeed", "")
        if limit.isdecimal() and int(limit) > 0:
            speed = min(int(limit), speed)
        default = "yes" if tags.get("junction") in {"roundabout", "circular"} else "no"
        direction = tags.get(
            "oneway:motorcycle", tags.get("oneway:motor_vehicle", tags.get("oneway", default))
        )
        mode = "motorcycle"
    f = b = 0
    if direction in {"yes", "1", "true", "no", "0", "false"}:
        f = speed
    if direction in {"-1", "reverse", "no", "0", "false"}:
        b = speed
    for suffix in ("forward", "backward"):
        keys = (mode,) if walk else ("motorcycle", "motor_vehicle", "vehicle")
        if any(tags.get(f"{k}:{suffix}") in BLOCKED for k in keys):
            if suffix == "forward":
                f = 0
            else:
                b = 0
    return f, b


def build(pbf: Path, raw: Path) -> dict[str, Any]:
    import osmium

    metadata = json.loads((raw / "hanoi_osm.json").read_text("utf8"))
    city = city_shape(raw / "vn_34.geojson")
    with gzip.open(raw / "hanoi_roads.jsonl.gz", "rt", encoding="utf8") as fh:
        ids = {json.loads(line)[0] for line in fh}
    if not ids or len(ids) != metadata["counts"]["roads"]:
        raise ValueError("Missing roads in source snapshot")
    source = (
        osmium.FileProcessor(pbf, osmium.osm.NODE | osmium.osm.WAY)
        .with_locations("sparse_mem_array")
        .with_filter(
            osmium.filter.KeyFilter(
                "highway", "barrier", "access", "foot", "motorcycle", "motor_vehicle", "vehicle"
            )
        )
    )
    stamp = source.header.get("osmosis_replication_timestamp")
    if not stamp or stamp != metadata["snapshot"]:
        raise ValueError("OSM snapshot mismatch")
    blocked: dict[int, tuple[bool, bool]] = {}
    nodes = array("q")
    coords = array("i")
    rates = array("B")
    for way in source:
        if isinstance(way, osmium.osm.Node):
            tags = dict(way.tags)
            permitted = (passable(tags, True), passable(tags, False))
            if not all(permitted):
                blocked[way.id] = permitted
            continue
        if not isinstance(way, osmium.osm.Way) or way.id not in ids:
            continue
        ids.remove(way.id)
        tags = dict(way.tags)
        f, b = speeds(tags, True)
        m, r = speeds(tags, False)
        if not any((f, b, m, r)):
            continue
        prev = None
        for node in way.nodes:
            loc = node.location
            if not loc.valid():
                prev = None
                continue
            x, y = loc.lon, loc.lat
            if prev:
                i, px, py = prev
                j = node.ref
                if (x, y) != (px, py) and i != j:
                    aw, am = blocked.get(i, (True, True))
                    bw, bm = blocked.get(j, (True, True))
                    flags = (
                        f if aw and bw else 0,
                        b if aw and bw else 0,
                        m if am and bm else 0,
                        r if am and bm else 0,
                    )
                    if any(flags):
                        nodes.extend((i, j))
                        coords.extend(round(v * 1e7) for v in (px, py, x, y))
                        rates.extend(flags)
            prev = (node.ref, x, y)
    if ids or not nodes:
        raise ValueError("PBF does not match the road inventory")
    xy = np.frombuffer(coords, dtype=np.int32).reshape(-1, 4)
    links = np.frombuffer(nodes, dtype=np.int64).reshape(-1, 2)
    speeds_kmh = np.frombuffer(rates, dtype=np.uint8).reshape(-1, 4)
    keep = np.empty(len(xy), dtype=bool)
    for start in range(0, len(xy), 30000):
        chunk = xy[start : start + 30000].reshape(-1, 2, 2) / 1e7
        keep[start : start + len(chunk)] = sh.covers(city, sh.linestrings(chunk))
    if not keep.any():
        raise ValueError("No paths in Hanoi")
    with NamedTemporaryFile(dir=raw, delete=False) as temp:
        tmp = Path(temp.name)
    try:
        with tmp.open("wb") as out:
            np.savez_compressed(
                out, version=1, snapshot=stamp, coords=xy[keep], nodes=links[keep], rates=speeds_kmh[keep]
            )
        tmp.replace(raw / "hanoi_network.npz")
    finally:
        tmp.unlink(missing_ok=True)
    return {
        "snapshot": stamp,
        "segments": int(keep.sum()),
        "walk": int(np.any(speeds_kmh[keep, :2], axis=1).sum()),
        "motorbike": int(np.any(speeds_kmh[keep, 2:], axis=1).sum()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("--dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()
    print(build(args.pbf, args.dir))
