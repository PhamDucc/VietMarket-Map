"""Nạp đường OSM trong vùng tải; giữ phần tuyến có chiều dài dương."""

import json
from typing import Any

import psycopg


def load_roads(conn: psycopg.Connection, data: dict[str, Any], coverage: dict[str, Any]) -> int:
    count = 0
    for element in data.get("elements", []):
        tags = element.get("tags", {})
        highway = tags.get("highway", "")
        if element.get("type") != "way" or highway.removesuffix("_link") not in (
            "primary",
            "secondary",
            "tertiary",
        ):
            continue
        coords = [[p["lon"], p["lat"]] for p in element.get("geometry", [])]
        if len(coords) < 2:
            raise ValueError("Đường thiếu geometry; không ghi đợt tải là hoàn tất.")
        result = conn.execute(
            """WITH g AS (
            SELECT ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)) geom),
            c AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s),4326) geom)
            INSERT INTO roads(osm_id,name,highway,geom,source_id,observed_at)
            SELECT %s,%s,%s,g.geom,'osm_roads',%s FROM g,c
            WHERE ST_Length(ST_CollectionExtract(ST_Intersection(g.geom,c.geom),2)::geography)>0
            ON CONFLICT(osm_id) DO UPDATE SET name=EXCLUDED.name,highway=EXCLUDED.highway,
            geom=EXCLUDED.geom,
            observed_at=COALESCE(EXCLUDED.observed_at,roads.observed_at)
            WHERE roads.source_id='osm_roads'""",
            (
                json.dumps({"type": "LineString", "coordinates": coords}),
                json.dumps(coverage),
                f"way/{element['id']}",
                tags.get("name"),
                highway,
                (element.get("timestamp") or "")[:10] or None,
            ),
        )
        count += result.rowcount
    return count
