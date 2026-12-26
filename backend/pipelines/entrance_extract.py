"""Optional local OSM supplement. Write only public map attributes and geometry."""

import gzip
import json
from pathlib import Path

from pipelines.hanoi_extract import city_shape


def extract(source: Path, raw: Path) -> int:
    import osmium
    import shapely as sh

    city = city_shape(raw / "vn_34.geojson")
    stream = (
        osmium.FileProcessor(source, osmium.osm.NODE | osmium.osm.WAY)
        .with_locations("sparse_mem_array")
        .with_filter(
            osmium.filter.KeyFilter(
                "entrance", "addr:full", "addr:place", "addr:housenumber", "building", "landuse", "highway"
            )
        )
    )
    factory = osmium.geom.WKBFactory()
    n = 0
    target = raw / "extra_osm.jsonl.gz"
    tmp = target.with_suffix(".part")
    with gzip.open(tmp, "wt", encoding="utf8") as out:
        for obj in stream:
            t = obj.tags
            entrance = t.get("entrance", "")
            full = t.get("addr:full", "")
            house = t.get("addr:housenumber", "")
            street = t.get("addr:street", "") or t.get("addr:place", "")
            name = t.get("name", "")
            if not (entrance or full or house or (name and (t.get("building") or t.get("landuse")))):
                continue
            if isinstance(obj, osmium.osm.Node):
                if not obj.location.valid():
                    continue
                p = sh.Point(obj.location.lon, obj.location.lat)
                rid = f"node/{obj.id}"
            elif isinstance(obj, osmium.osm.Way):
                try:
                    geom = sh.from_wkb(factory.create_linestring(obj.nodes))
                    if not geom.is_ring:
                        continue
                    p = sh.Polygon(geom.coords).representative_point()
                except (ValueError, RuntimeError, osmium.InvalidLocationError):
                    continue
                rid = f"way/{obj.id}"
            else:
                continue
            if not city.contains(p):
                continue
            row = [
                rid,
                entrance,
                name if t.get("building") or t.get("landuse") else "",
                house,
                street,
                full,
                p.x,
                p.y,
            ]
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    if n:
        tmp.replace(target)
    return n
