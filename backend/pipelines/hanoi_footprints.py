"""Extract Hanoi building footprints and partial civic addresses from a local OSM PBF."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

import shapely as sh

from pipelines.hanoi_extract import city_shape


def extract(pbf: Path, city_file: Path, output: Path) -> dict[str, int]:
    import osmium

    if output.exists():
        raise FileExistsError(output)
    city = city_shape(city_file)
    stream = (
        osmium.FileProcessor(pbf, osmium.osm.NODE | osmium.osm.WAY)
        .with_locations("sparse_mem_array")
        .with_filter(osmium.filter.KeyFilter("building", "addr:housenumber"))
    )
    factory = osmium.geom.WKBFactory()
    counts: Counter[str] = Counter()
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with gzip.open(temp, "wt", encoding="utf8", compresslevel=3) as out:
            for obj in stream:
                number = obj.tags.get("addr:housenumber", "")
                street = obj.tags.get("addr:street", "")
                if isinstance(obj, osmium.osm.Node):
                    if not number or street or not obj.location.valid():
                        continue
                    geom = sh.Point(obj.location.lon, obj.location.lat)
                    typ = "node"
                elif isinstance(obj, osmium.osm.Way):
                    if (
                        obj.tags.get("building", "no") in {"no", "construction", "roof", "ruins"}
                        or len(obj.nodes) < 4
                    ):
                        continue
                    try:
                        line = sh.from_wkb(factory.create_linestring(obj.nodes))
                    except (RuntimeError, osmium.InvalidLocationError):
                        continue
                    if not line.is_ring:
                        continue
                    geom = sh.Polygon(line.coords)
                    if not geom.is_valid or geom.area <= 0:
                        continue
                    typ = "way"
                else:
                    continue
                if not city.covers(geom):
                    continue
                counts["footprints" if typ == "way" else "partial_nodes"] += 1
                if number and not street:
                    counts["missing_street"] += 1
                out.write(
                    json.dumps(
                        [f"{typ}/{obj.id}", number, street, sh.to_wkt(geom, rounding_precision=7)],
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        if not counts["footprints"]:
            raise ValueError("No Hanoi buildings")
        temp.rename(output)
    finally:
        temp.unlink(missing_ok=True)
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("pbf", "city_file", "output"):
        parser.add_argument(field, type=Path)
    print(extract(**vars(parser.parse_args())))
