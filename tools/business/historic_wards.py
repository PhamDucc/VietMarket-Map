"""Build an optional local index of complete pre-merger OSM ward relations."""

import argparse
import json
from pathlib import Path

import shapely as sh
from shapely.geometry import shape
from toa_do import flat


def polygon(paths):
    if not paths:
        return None
    parts, cuts, dangling, invalid = sh.polygonize_full(paths)
    if parts.is_empty or any(not g.is_empty for g in (cuts, dangling, invalid)):
        raise ValueError("Incomplete rings")
    return sh.union_all(sh.get_parts(parts))


def extract(pbf, raw):
    import osmium

    wards = json.loads((raw / "hn_126_danso_2025.geojson").read_text("utf-8-sig"))
    city = sh.union_all([shape(f["geometry"]) for f in wards["features"]])
    sh.prepare(city)
    relations = {}
    for obj in osmium.FileProcessor(str(pbf), osmium.osm.RELATION):
        tags = obj.tags
        if tags.get("boundary") != "historic" or tags.get("admin_level") != "8":
            continue
        name = flat(tags.get("name", ""))
        members = [(m.ref, m.role) for m in obj.members if m.type == "w" and m.role in ("", "inner", "outer")]
        if (
            name
            and members
            and not any(m.type == "r" and m.role in ("inner", "outer", "") for m in obj.members)
        ):
            relations[obj.id] = name, members
    ids = {way for _, members in relations.values() for way, _ in members}
    ways = {}
    factory = osmium.geom.WKBFactory()
    stream = osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY)
    for obj in stream.with_locations("sparse_mem_array").with_filter(osmium.filter.IdFilter(ids)):
        if obj.is_way() and obj.id in ids:
            try:
                ways[obj.id] = sh.from_wkb(factory.create_linestring(obj.nodes))
            except (osmium.InvalidLocationError, RuntimeError):
                continue
    out = []
    for rid, (name, members) in relations.items():
        if not all(w in ways for w, _ in members):
            continue
        try:
            region = polygon([ways[w] for w, role in members if role != "inner"])
            holes = polygon([ways[w] for w, role in members if role == "inner"])
            if region is None:
                continue
            if holes is not None:
                region = region.difference(holes)
            if region.is_valid and not region.is_empty and city.contains(region.representative_point()):
                out.append([name, rid, region.wkt])
        except (ValueError, sh.errors.GEOSException):
            continue
    if not out:
        raise ValueError("No complete historic Hanoi wards in this snapshot")
    target = raw / "hanoi_historic_wards.json"
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(out, ensure_ascii=False), "utf8")
    temp.replace(target)
    return len(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    print("Historic Hanoi ward polygons:", extract(args.pbf, args.raw))
