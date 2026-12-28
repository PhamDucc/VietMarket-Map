"""Bulk-load clipped OpenStreetMap extracts with a single transaction."""

import argparse
import datetime
import gzip
import json
import math
from pathlib import Path
from typing import Any

import psycopg
import shapely

from pipelines.hanoi_extract import city_shape
from pipelines.load import common
from pipelines.load.osm import load_pois


def rows(path: Path, fields: int):
    with gzip.open(path, "rt", encoding="utf8") as stream:
        for i, line in enumerate(stream, 1):
            row = json.loads(line)
            if not isinstance(row, list) or len(row) != fields:
                raise ValueError(f"Malformed {path.name} at line {i}")
            yield row


def save_roads(cur: psycopg.Cursor, path: Path, city: Any, observed: datetime.date) -> int:
    cur.execute("""CREATE TEMP TABLE new_roads (
        osm_id bigint PRIMARY KEY, name text, highway text NOT NULL, access text, foot text, oneway text,
        service text, geom geometry(MultiLineString,4326) NOT NULL) ON COMMIT DROP""")
    n = 0
    west, south, east, north = city.bounds
    with cur.copy("COPY new_roads FROM STDIN") as cp:
        for row in rows(path, 8):
            line = shapely.from_wkt(row[-1])
            xmin, ymin, xmax, ymax = line.bounds
            if (
                not line.is_valid
                or line.is_empty
                or line.geom_type != "MultiLineString"
                or not (
                    west - 1e-6 <= xmin <= xmax <= east + 1e-6
                    and south - 1e-6 <= ymin <= ymax <= north + 1e-6
                )
                or not shapely.intersects(city, line)
            ):
                raise ValueError(f"Unexpected road geometry at row {n + 1}")
            row[-1] = "SRID=4326;" + row[-1]
            cp.write_row(row)
            n += 1
    cur.execute("""INSERT INTO sources(source_id,name,url,license,geo_level,updated_at)
        VALUES ('osm_roads','OpenStreetMap contributors','https://www.openstreetmap.org/copyright','ODbL','Đoạn đường',CURRENT_DATE)
        ON CONFLICT(source_id) DO UPDATE SET updated_at=CURRENT_DATE""")
    cur.execute(
        """INSERT INTO road_segments(osm_id,name,highway,access,foot,oneway,service,geom,source_id,observed_at)
        SELECT osm_id,name,highway,access,foot,oneway,service,geom,'osm_roads',%s FROM new_roads
        ON CONFLICT(osm_id) DO UPDATE SET
        name=excluded.name,highway=excluded.highway,access=excluded.access,foot=excluded.foot,
        oneway=excluded.oneway,service=excluded.service,geom=excluded.geom,observed_at=excluded.observed_at
        WHERE road_segments.source_id='osm_roads'""",
        (observed,),
    )
    return n


def load(raw: Path):
    city = city_shape(raw / "vn_34.geojson")
    manifest = json.loads((raw / "hanoi_osm.json").read_text("utf8"))
    expected = manifest["counts"]
    # Ngày của bản chụp OSM (UTC), không phải ngày chạy lệnh nạp.
    observed = datetime.datetime.fromisoformat(manifest["snapshot"]).date()
    points = {}
    for key, name, category, x, y in rows(raw / "hanoi_pois.jsonl.gz", 5):
        if (
            key in points
            or not math.isfinite(x)
            or not math.isfinite(y)
            or not shapely.contains_xy(city, x, y)
        ):
            raise ValueError("Invalid, duplicate or out-of-city point")
        points[key] = (name, category, x, y)
    if len(points) != expected["pois"] or not points:
        raise ValueError("Unexpected POI count")
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT ST_AsBinary(geom) FROM admin_units WHERE geo_code='01' AND level='tinh'")
        boundary = cur.fetchone()
        if not boundary or not shapely.equals(city, shapely.from_wkb(bytes(boundary[0]))):
            raise ValueError("Import matching Hanoi boundaries first")
        count = save_roads(cur, raw / "hanoi_roads.jsonl.gz", city, observed)
        if count != expected["roads"] or not count:
            raise ValueError("Unexpected road count")
        common.ensure_sources(conn, ["osm_pois"])
        load_pois(conn, points, observed)
        common.refresh(conn)
    print("Roads read:", count, "POIs read:", len(points))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=common.RAW_DIR)
    load(parser.parse_args().dir)
