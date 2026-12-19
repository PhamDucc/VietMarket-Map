"""Import local Overpass exports or fetch one bounded tile. Never replace another tile."""

import argparse
import json
from pathlib import Path
from typing import Any

from shapely.geometry import LineString

from pipelines.extract.osm import Bbox, bbox_str, overpass
from pipelines.load import common
from pipelines.load.osm import load_pois
from pipelines.run import parse_bbox
from pipelines.transform.osm import parse_pois


def request_text(layer: str, bbox: Bbox) -> str:
    south, west, north, east = bbox
    if not (20 <= south < north <= 22 and 105 <= west < east <= 107):
        raise ValueError("Use south,west,north,east around Hanoi")
    box = bbox_str(bbox)
    if layer == "roads":
        return f'[out:json][timeout:120];way["highway"]({box});out geom;'
    tags = [
        '"amenity"~"^(cafe|school|university|college|marketplace|hospital|pharmacy|bank|clinic|restaurant)$"',
        '"office"',
        '"highway"="bus_stop"',
        '"railway"~"^(station|halt)$"',
        '"shop"~"^(tea|coffee|beverages|convenience|supermarket|mall)$"',
        '"cuisine"~"bubble_tea|coffee_shop"',
    ]
    expr = "".join(f"nwr[{tag}]({box});" for tag in tags)
    return f"[out:json][timeout:120];({expr});out center tags;"


def road_rows(data: dict[str, Any]) -> list[tuple[Any, ...]]:
    ways = {}
    for way in data["elements"]:
        tags = way.get("tags", {})
        if way["type"] != "way" or not tags.get("highway"):
            continue
        line = LineString([(pt["lon"], pt["lat"]) for pt in way["geometry"]])
        if not line.is_valid or line.length <= 0:
            raise ValueError("Invalid road geometry")
        ways[way["id"]] = (
            way["id"],
            *(tags.get(k) for k in ("name", "highway", "access", "foot", "oneway", "service")),
            line.wkt,
        )
    return list(ways.values())


def ingest(data: dict[str, Any], layer: str) -> int:
    if data.get("remark") or not data.get("elements"):
        raise ValueError("Empty or truncated response")
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT ST_AsBinary(geom) FROM admin_units WHERE geo_code='01' AND level='tinh'")
        city = cur.fetchone()
        if not city:
            raise ValueError("Import administrative boundaries first")
        if layer == "pois":
            from shapely import contains_xy, from_wkb, prepare

            shape = from_wkb(bytes(city[0]))
            prepare(shape)
            points = {k: v for k, v in parse_pois(data).items() if contains_xy(shape, v[2], v[3])}
            common.ensure_sources(conn, ["osm_pois"])
            load_pois(conn, points)
            n = len(points)
        else:
            cur.execute("""INSERT INTO sources(source_id,name,url,license,geo_level,updated_at)
                VALUES ('osm_roads','OpenStreetMap contributors','https://www.openstreetmap.org/copyright','ODbL','Đoạn đường',CURRENT_DATE)
                ON CONFLICT(source_id) DO UPDATE SET updated_at=CURRENT_DATE""")
            cur.execute(
                """CREATE TEMP TABLE incoming_roads (osm_id bigint, name text, highway text, access text, foot text, oneway text, service text, wkt text) ON COMMIT DROP"""
            )
            with cur.copy("COPY incoming_roads FROM STDIN") as cp:
                for row in road_rows(data):
                    cp.write_row(row)
            cur.execute("""WITH clipped AS MATERIALIZED (
                SELECT r.*,ST_Multi(ST_CollectionExtract(ST_Intersection(a.geom,ST_GeomFromText(wkt,4326)),2)) line
                FROM incoming_roads r JOIN admin_units a ON a.geo_code='01')
                INSERT INTO road_segments(osm_id,name,highway,access,foot,oneway,service,geom,source_id)
                SELECT osm_id,name,highway,access,foot,oneway,service,line,'osm_roads' FROM clipped WHERE NOT ST_IsEmpty(line)
                ON CONFLICT(osm_id) DO UPDATE SET name=excluded.name,highway=excluded.highway,access=excluded.access,
                foot=excluded.foot,oneway=excluded.oneway,service=excluded.service,geom=excluded.geom,observed_at=CURRENT_DATE""")
            n = cur.rowcount
            if not n:
                raise ValueError("No roads inside city")
        common.refresh(conn)
        return n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("layer", choices=["roads", "pois"])
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path)
    source.add_argument("--bbox", help="south,west,north,east")
    a = ap.parse_args()
    raw = (
        json.loads(a.file.read_text("utf-8-sig"))
        if a.file
        else overpass(request_text(a.layer, parse_bbox(a.bbox)))
    )
    print(a.layer, ingest(raw, a.layer))


if __name__ == "__main__":
    main()
