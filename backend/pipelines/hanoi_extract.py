"""Build local gzip layers for Hanoi from a Geofabrik Vietnam OSM PBF snapshot."""

import argparse
import gzip
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import shapely
from shapely.geometry import MultiLineString, Polygon, shape

from pipelines.load.common import RAW_DIR
from pipelines.transform.osm import categorize

TAGS = ("highway", "amenity", "shop", "office", "railway", "cuisine")
ROAD_FIELDS = ("highway", "access", "foot", "oneway", "service")
NOT_ROAD = {"proposed", "construction", "abandoned", "razed", "platform", "bus_stop", "rest_area", "services"}


def city_shape(path: Path) -> Any:
    fc = json.loads(path.read_text("utf-8-sig"))
    (boundary,) = [shape(f["geometry"]) for f in fc["features"] if f["properties"]["ma_tinh"] == "01"]
    boundary = shapely.make_valid(boundary)
    if boundary.is_empty or boundary.area <= 0:
        raise ValueError("Invalid Hanoi boundary")
    shapely.prepare(boundary)
    return boundary


def clipped_line(city: Any, line: Any) -> Any:
    if line.is_empty or not line.is_valid or not city.intersects(line):
        return None
    if city.covers(line):
        return MultiLineString([line])
    cut = city.intersection(line)
    pieces = [p for p in shapely.get_parts(cut) if p.geom_type == "LineString" and p.length > 0]
    return MultiLineString(pieces) if pieces else None


def extract(pbf: Path, raw: Path):
    import osmium

    city = city_shape(raw / "vn_34.geojson")
    west, south, east, north = city.bounds
    stream = (
        osmium.FileProcessor(pbf, osmium.osm.NODE | osmium.osm.WAY)
        .with_locations("sparse_mem_array")
        .with_filter(osmium.filter.KeyFilter(*TAGS))
    )
    date = stream.header.get("osmosis_replication_timestamp")
    stats: Counter[str] = Counter()
    factory = osmium.geom.WKBFactory()
    paths = [raw / "hanoi_roads.jsonl.gz", raw / "hanoi_pois.jsonl.gz"]
    temps = [p.with_name(p.name + ".part") for p in paths]
    with (
        gzip.open(temps[0], "wt", encoding="utf8", compresslevel=4) as roads,
        gzip.open(temps[1], "wt", encoding="utf8", compresslevel=4) as pois,
    ):
        for obj in stream:
            if isinstance(obj, osmium.osm.Node):
                point = obj.location
                if not point.valid() or not (west <= point.lon <= east and south <= point.lat <= north):
                    continue
                x, y = point.lon, point.lat
                prefix = "node/"
            else:
                if not isinstance(obj, osmium.osm.Way) or len(obj.nodes) < 2:
                    continue
                try:
                    wkb = factory.create_linestring(obj.nodes)
                except (RuntimeError, osmium.InvalidLocationError):
                    stats["invalid_ways_country"] += 1
                    continue
                line = shapely.from_wkb(wkb)
                left, bottom, right, top = line.bounds
                if right < west or top < south or left > east or bottom > north:
                    continue
                highway = obj.tags.get("highway")
                if highway and highway not in NOT_ROAD and obj.tags.get("area") != "yes":
                    visible = clipped_line(city, line)
                    if visible is not None:
                        label = obj.tags.get("name:vi") or obj.tags.get("name")
                        row = [
                            obj.id,
                            label,
                            *(obj.tags.get(k) for k in ROAD_FIELDS),
                            shapely.to_wkt(visible, rounding_precision=8),
                        ]
                        roads.write(json.dumps(row, ensure_ascii=False) + "\n")
                        stats["roads"] += 1
                        if stats["roads"] % 25000 == 0:
                            print("Extracted roads", stats["roads"], flush=True)
                if not categorize(dict(obj.tags)):
                    continue
                poly = Polygon(line.coords) if line.is_ring and len(line.coords) >= 4 else line
                pt = poly.representative_point()
                x, y = pt.x, pt.y
                prefix = "way/"
            if not shapely.contains_xy(city, x, y):
                continue
            tags = dict(obj.tags)
            cat = categorize(tags)
            if cat and math.isfinite(x) and math.isfinite(y):
                row = [prefix + str(obj.id), tags.get("name:vi") or tags.get("name"), cat, x, y]
                pois.write(json.dumps(row, ensure_ascii=False) + "\n")
                stats["pois"] += 1
                stats[cat] += 1
    if not stats["roads"] or not stats["pois"]:
        raise ValueError("Empty extract. Previous files preserved.")
    for tmp, path in zip(temps, paths, strict=True):
        tmp.replace(path)
    manifest = {
        "source": pbf.name,
        "snapshot": date,
        "attribution": "© OpenStreetMap contributors, ODbL 1.0, via Geofabrik",
        "license": "https://www.openstreetmap.org/copyright",
        "coverage": "Hanoi boundary 01, nodes and ways only",
        "counts": stats,
    }
    (raw / "hanoi_osm.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("--dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()
    extract(args.pbf, args.dir)
