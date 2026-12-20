"""Extract only mapped house-number and street pairs inside Hanoi. No person or contact tags."""

import argparse
import gzip
import json
from pathlib import Path

import shapely
from shapely.geometry import Polygon

from pipelines.hanoi_extract import city_shape
from pipelines.load.common import RAW_DIR


def extract_addresses(pbf: Path, raw: Path) -> int:
    import osmium

    city = city_shape(raw / "vn_34.geojson")
    stream = (
        osmium.FileProcessor(pbf, osmium.osm.NODE | osmium.osm.WAY)
        .with_locations("sparse_mem_array")
        .with_filter(osmium.filter.KeyFilter("addr:housenumber"))
    )
    path = raw / "hanoi_addresses.jsonl.gz"
    tmp = path.with_name(path.name + ".part")
    n = 0
    factory = osmium.geom.WKBFactory()
    with gzip.open(tmp, "wt", encoding="utf8", compresslevel=5) as out:
        for obj in stream:
            number = obj.tags.get("addr:housenumber")
            street = obj.tags.get("addr:street")
            if not number or not street:
                continue
            if isinstance(obj, osmium.osm.Node):
                if not obj.location.valid():
                    continue
                x, y = obj.location.lon, obj.location.lat
                typ = "node"
            elif isinstance(obj, osmium.osm.Way):
                if len(obj.nodes) < 4:
                    continue
                try:
                    line = shapely.from_wkb(factory.create_linestring(obj.nodes))
                except (RuntimeError, osmium.InvalidLocationError):
                    continue
                if not line.is_ring:
                    continue
                polygon = Polygon(line.coords)
                if not polygon.is_valid:
                    continue
                pt = polygon.representative_point()
                x, y = pt.x, pt.y
                typ = "way"
            else:
                continue
            if not shapely.contains_xy(city, x, y):
                continue
            out.write(
                json.dumps([f"{typ}/{obj.id}", number, street, round(x, 7), round(y, 7)], ensure_ascii=False)
                + "\n"
            )
            n += 1
    if n == 0:
        raise ValueError("No numbered addresses")
    tmp.replace(path)
    return n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("--dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()
    print("OSM addresses", extract_addresses(args.pbf, args.dir))
