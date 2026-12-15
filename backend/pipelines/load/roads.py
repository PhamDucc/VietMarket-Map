"""Nạp đường OSM trong vùng tải; giữ phần tuyến có chiều dài dương."""

import json
from typing import Any

import psycopg
from shapely.geometry import mapping

from pipelines.transform.roads import parse_roads


def load_roads(conn: psycopg.Connection, data: dict[str, Any], coverage: dict[str, Any]) -> int:
    count = 0
    roads = parse_roads(data)
    for road in roads:
        # DE-9IM chiều giao bằng 1: giữ đoạn tuyến trong polygon hoặc dọc cạnh,
        # bỏ trường hợp chỉ chạm điểm; không cần dựng geometry giao trung gian.
        result = conn.execute(
            """WITH g AS (
            SELECT ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)) geom),
            c AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s),4326) geom)
            INSERT INTO roads(osm_id,name,highway,geom,source_id,observed_at)
            SELECT %s,%s,%s,g.geom,'osm_roads',%s FROM g,c
            WHERE ST_Intersects(g.geom,c.geom)
              AND (ST_Relate(g.geom,c.geom,'1********') OR ST_Relate(g.geom,c.geom,'*1*******'))
            ON CONFLICT(osm_id) DO UPDATE SET name=EXCLUDED.name,highway=EXCLUDED.highway,
            geom=EXCLUDED.geom,
            observed_at=COALESCE(EXCLUDED.observed_at,roads.observed_at)
            WHERE roads.source_id='osm_roads'""",
            (
                json.dumps(mapping(road.geom)),
                json.dumps(coverage),
                road.osm_id,
                road.name,
                road.highway,
                road.observed_at,
            ),
        )
        count += result.rowcount
    return count
