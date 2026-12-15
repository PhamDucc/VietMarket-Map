"""Tạo lưới bằng PostGIS; phiên bản đã tồn tại không được thay đổi hình hoặc tập ô."""

import hashlib
import json
import re
from typing import Any

import psycopg

from pipelines.transform.grid import CELL_SIZE, CRS, METHOD


def build_grid(conn: psycopg.Connection, ward: str, version: str) -> dict[str, Any]:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", version):
        raise ValueError("grid_version chỉ dùng chữ, số, gạch ngang/gạch dưới (1–60 ký tự).")
    conn.execute("SELECT pg_advisory_xact_lock(20251215,4)")
    parent = conn.execute(
        """SELECT ST_AsBinary(geom),geography_version FROM admin_units
        WHERE geo_code=%s AND level='xa_phuong' AND source_id<>'demo' FOR SHARE""",
        (ward,),
    ).fetchone()
    if not parent:
        raise ValueError("Cần ranh giới phường thật đã nạp trước khi dựng lưới.")
    # Temp table chỉ sống trong transaction; không sửa schema dự án.
    conn.execute("DROP TABLE IF EXISTS pg_temp.prepared_grid")
    conn.execute(
        """CREATE TEMP TABLE prepared_grid ON COMMIT DROP AS
        WITH w AS (SELECT ST_Transform(geom,32648) geom FROM admin_units WHERE geo_code=%s),
        clipped AS (SELECT s.i col_index,s.j row_index,s.geom full_geom,
            ST_Multi(ST_CollectionExtract(ST_Intersection(s.geom,w.geom),3)) geom
            FROM w CROSS JOIN LATERAL ST_SquareGrid(250,w.geom) s)
        SELECT row_index,col_index,geom,
            CASE WHEN ST_Covers(geom,ST_Centroid(full_geom)) THEN ST_Centroid(full_geom)
                 ELSE ST_PointOnSurface(geom) END point
        FROM clipped WHERE NOT ST_IsEmpty(geom) AND ST_Area(geom)>0""",
        (ward,),
    )
    count = conn.execute("SELECT count(*) FROM prepared_grid").fetchone()
    if not count or not count[0]:
        raise ValueError("Không tạo được ô có diện tích dương.")
    existing = conn.execute(
        "SELECT count(*) FROM grid_cell WHERE geo_code=%s AND grid_version=%s", (ward, version)
    ).fetchone()
    if existing and existing[0]:
        mismatch = conn.execute(
            """SELECT EXISTS(SELECT 1 FROM prepared_grid p FULL JOIN
            (SELECT * FROM grid_cell WHERE geo_code=%s AND grid_version=%s) g
            USING(row_index,col_index)
            WHERE g.cell_id IS NULL OR p.geom IS NULL
               OR NOT ST_Equals(g.geom,ST_Transform(p.geom,4326))
               OR NOT ST_Equals(g.representative_point,ST_Transform(p.point,4326)))""",
            (ward, version),
        ).fetchone()
        if mismatch and mismatch[0]:
            raise ValueError(
                "Hình/tập ô của phiên bản đã đổi; dùng grid_version mới, không ghi đè hoặc xóa ô cũ."
            )
    config = {
        "ward_code": ward,
        "grid_version": version,
        "crs": CRS,
        "cell_size_m": CELL_SIZE,
        "origin_m": [0, 0],
        "pixel_rule": "floor(x/250), floor(y/250); cạnh thuộc đông/bắc",
        "ward_geography_version": parent[1],
        "ward_geometry_sha256": hashlib.sha256(bytes(parent[0])).hexdigest(),
        "representative_point": "tâm ô đầy đủ nếu được phần cắt bao phủ, nếu không PointOnSurface",
    }
    source_id = f"grid:{ward}:{version}"
    previous = conn.execute("SELECT note FROM sources WHERE source_id=%s", (source_id,)).fetchone()
    if previous and json.loads(previous[0]) != config:
        raise ValueError("Metadata của phiên bản lưới khác lần trước; cần phiên bản mới.")
    conn.execute(
        """INSERT INTO sources(source_id,name,license,geo_level,note,accessed_at)
        VALUES (%s,'Lưới 250 m cắt theo hình OSM','ODbL 1.0 (hình ranh giới OSM)','lưới 250 m',%s,CURRENT_TIMESTAMP)
        ON CONFLICT(source_id) DO UPDATE SET accessed_at=CURRENT_TIMESTAMP""",
        (source_id, json.dumps(config, ensure_ascii=False)),
    )
    conn.execute(
        """INSERT INTO grid_cell(cell_id,geo_code,grid_version,row_index,col_index,geom,representative_point)
        SELECT 'GRID:' || %s || ':' || %s || ':' || row_index || ':' || col_index,
            %s,%s,row_index,col_index,ST_Transform(geom,4326),ST_Transform(point,4326)
        FROM prepared_grid ON CONFLICT(cell_id) DO NOTHING""",
        (ward, version, ward, version),
    )
    version_mapping = []
    for old, new, old_version, overlap in conn.execute(
        """SELECT a.cell_id,b.cell_id,a.grid_version,
        ST_Area(ST_Transform(ST_Intersection(a.geom,b.geom),32648))
        FROM grid_cell a JOIN grid_cell b ON a.geo_code=b.geo_code AND ST_Intersects(a.geom,b.geom)
        WHERE b.geo_code=%s AND b.grid_version=%s AND a.grid_version<>%s
          AND ST_Area(ST_Intersection(a.geom,b.geom))>0
        ORDER BY a.cell_id,b.cell_id""",
        (ward, version, version),
    ):
        version_mapping.append(
            {"old_cell_id": old, "old_grid_version": old_version, "new_cell_id": new, "overlap_m2": overlap}
        )
    return {**config, "cells": count[0], "source_id": source_id, "version_mapping": version_mapping}


def save_population(
    conn: psycopg.Connection,
    ward: str,
    version: str,
    period: str,
    groups: dict[tuple[int, int], dict[str, Any]],
    provenance: dict[str, Any],
) -> dict[str, Any]:
    cells = conn.execute(
        "SELECT cell_id,row_index,col_index FROM grid_cell WHERE geo_code=%s AND grid_version=%s ORDER BY row_index,col_index",
        (ward, version),
    ).fetchall()
    keys = {(r, c) for _, r, c in cells}
    if set(groups) - keys:
        raise ValueError("Có pixel thuộc phường nhưng không khớp ô lưới; rollback, không bỏ pixel ngầm.")
    missing = 0
    for code, row, col in cells:
        stats = groups.get(
            (row, col),
            {
                "pixels_total": 0,
                "pixels_valid": 0,
                "available_sum": 0.0,
                "population": None,
                "coverage": None,
            },
        )
        missing += stats["population"] is None
        conn.execute(
            """INSERT INTO grid_metrics(cell_id,grid_version,period,method_version,
            population_cell,population_coverage,source_id,metadata)
            VALUES (%s,%s,%s,%s,%s,%s,'worldpop',%s::jsonb)
            ON CONFLICT(cell_id,grid_version,period,method_version) DO UPDATE SET
            population_cell=EXCLUDED.population_cell,population_coverage=EXCLUDED.population_coverage,
            metadata=EXCLUDED.metadata""",
            (
                code,
                version,
                period,
                METHOD,
                stats["population"],
                stats["coverage"],
                json.dumps(
                    {
                        **provenance,
                        **stats,
                        "observation_status": "modeled",
                        "reason": "no_pixel_centers"
                        if not stats["pixels_total"]
                        else "nodata"
                        if stats["population"] is None
                        else None,
                    }
                ),
            ),
        )
    return {
        "cells_missing_population": missing,
        "cells_complete_population": len(cells) - missing,
        "pixels_total": sum(g["pixels_total"] for g in groups.values()),
        "pixels_valid": sum(g["pixels_valid"] for g in groups.values()),
        "available_pixels_sum": sum(g["available_sum"] for g in groups.values()),
        "population_total": sum(g["population"] for g in groups.values()) if not missing else None,
    }


def export_geojson(conn: psycopg.Connection, ward: str, version: str) -> dict[str, Any]:
    features = []
    for code, row, col, geom, point, area in conn.execute(
        """SELECT cell_id,row_index,col_index,
        ST_AsGeoJSON(geom),ST_AsGeoJSON(representative_point),ST_Area(ST_Transform(geom,32648))
        FROM grid_cell WHERE geo_code=%s AND grid_version=%s ORDER BY row_index,col_index""",
        (ward, version),
    ):
        features.append(
            {
                "type": "Feature",
                "geometry": json.loads(geom),
                "properties": {
                    "cell_id": code,
                    "geo_code": ward,
                    "grid_version": version,
                    "row_index": row,
                    "col_index": col,
                    "area_m2": area,
                    "representative_point": json.loads(point),
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}
