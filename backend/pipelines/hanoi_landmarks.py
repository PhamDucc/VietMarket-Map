"""Build a file of named buildings, residential complexes and house numbers from a local PBF."""

import argparse
import gzip
import json
from pathlib import Path

import shapely
from shapely.geometry import Polygon

from pipelines.hanoi_extract import city_shape
from pipelines.load.common import RAW_DIR

TAGS = ("building", "building:part", "office", "landuse", "amenity", "shop", "tourism", "place", "industrial")


def extract(pbf: Path, raw: Path) -> int:
    import osmium

    shape = city_shape(raw / "vn_34.geojson")
    path = raw / "hanoi_landmarks.jsonl.gz"
    tmp = path.with_suffix(".part")
    stream = (
        osmium.FileProcessor(pbf, osmium.osm.NODE | osmium.osm.WAY)
        .with_locations("sparse_mem_array")
        .with_filter(osmium.filter.KeyFilter(*TAGS, "addr:housenumber"))
    )
    factory = osmium.geom.WKBFactory()
    total = 0
    with gzip.open(tmp, "wt", encoding="utf8", compresslevel=4) as out:
        for item in stream:
            tags = item.tags
            kind = next(
                (k for k in TAGS if tags.get(k) and tags.get(k) not in {"no", "construction", "disused"}), ""
            )
            if kind == "place" and tags.get(kind) not in {
                "neighbourhood",
                "quarter",
                "hamlet",
                "village",
                "suburb",
            }:
                continue
            names = (
                list(
                    dict.fromkeys(
                        tags.get(k)
                        for k in ("name", "name:vi", "alt_name", "short_name", "name:en")
                        if tags.get(k)
                    )
                )
                if kind
                else []
            )
            no = tags.get("addr:housenumber", "")
            street = tags.get("addr:street", "")
            if not names and not no:
                continue
            if isinstance(item, osmium.osm.Node):
                if not item.location.valid():
                    continue
                x, y = item.location.lon, item.location.lat
                typ = "node"
            elif isinstance(item, osmium.osm.Way) and len(item.nodes) >= 4 and item.is_closed():
                try:
                    line = shapely.from_wkb(factory.create_linestring(item.nodes))
                except (RuntimeError, osmium.InvalidLocationError):
                    continue
                if not line.is_ring:
                    continue
                poly = Polygon(line.coords)
                if not poly.is_valid:
                    continue
                pt = poly.representative_point()
                x, y = pt.x, pt.y
                typ = "way"
            else:
                continue
            if not shapely.contains_xy(shape, x, y):
                continue
            out.write(
                json.dumps(
                    [
                        f"{typ}/{item.id}",
                        kind,
                        tags.get(kind, "") if kind else "",
                        names,
                        no,
                        street,
                        round(x, 7),
                        round(y, 7),
                    ],
                    ensure_ascii=False,
                )
                + "\n"
            )
            total += 1
    if not total:
        raise ValueError("No Hanoi landmarks in PBF")
    tmp.replace(path)
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("--dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()
    print("Numbered addresses and named places", extract(args.pbf, args.dir))
