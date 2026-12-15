"""Truy vấn thành phần bằng geography và lưu một batch chỉ số trong cùng transaction."""

import json
from typing import Any

import psycopg
from psycopg.rows import dict_row

from pipelines.transform.grid import METHOD as POPULATION_METHOD
from pipelines.transform.grid_indicators import METHOD, SEARCH_RADIUS, calculate
from pipelines.transform.roads import MAIN_HIGHWAYS


def _coverage(conn: psycopg.Connection, ward: str, layer: str) -> dict[str, Any] | None:
    # Chọn một snapshot cho cả lưới; không ghép những lần tải khác nhau để tuyên bố đủ nguồn.
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """SELECT c.coverage_id,c.batch_id,c.status,c.period,c.source_id,
                c.accessed_at::text,c.metadata
            FROM data_coverage c JOIN admin_units a ON a.geo_code=%s
            WHERE c.source_id=%s AND c.layer=%s AND c.period='snapshot'
              AND ST_Intersects(c.geom,a.geom)
              AND (c.metadata->>'ward_code' IS NULL OR c.metadata->>'ward_code'=%s)
            ORDER BY c.accessed_at DESC,c.coverage_id DESC LIMIT 1""",
            (ward, f"osm_{layer}", layer, ward),
        )
        return cursor.fetchone()


def compute(
    conn: psycopg.Connection,
    ward: str,
    version: str,
    period: str,
    *,
    excluded_ids: tuple[str, ...] = (),
    excluded_brands: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Không ghi DB; loại OSM ID/thương hiệu chỉ ảnh hưởng C và tập đối thủ."""
    poi_cov, road_cov = _coverage(conn, ward, "pois"), _coverage(conn, ward, "roads")
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """SELECT g.cell_id,m.population_cell,m.population_coverage,m.metadata population_metadata,
              COALESCE(pc.status='complete' AND ST_Covers(pc.geom,
                ST_Buffer(g.representative_point::geography,400)::geometry),false) pois_complete,
              COALESCE(pc.status='complete' AND rc.status='complete'
                AND ST_Covers(pc.geom,ST_Buffer(g.representative_point::geography,800)::geometry)
                AND ST_Covers(rc.geom,ST_Buffer(g.representative_point::geography,800)::geometry),false)
                nearest_complete,
              p.education_400m,p.office_400m,p.transit_400m,p.nearest_transit_m,
              p.competitors_400m,p.verified_competitors,p.competitors,r.nearest_road_m
            FROM grid_cell g
            JOIN admin_units a ON a.geo_code=g.geo_code AND a.level='xa_phuong' AND a.source_id<>'demo'
            LEFT JOIN grid_metrics m ON m.cell_id=g.cell_id AND m.grid_version=g.grid_version
                AND m.period=%s AND m.method_version=%s AND m.source_id='worldpop'
            LEFT JOIN data_coverage pc ON pc.coverage_id=%s
            LEFT JOIN data_coverage rc ON rc.coverage_id=%s
            CROSS JOIN LATERAL (
                SELECT count(*) FILTER(WHERE category='education' AND in_radius)::int education_400m,
                    count(*) FILTER(WHERE category='office' AND in_radius)::int office_400m,
                    count(*) FILTER(WHERE category='transit' AND in_radius)::int transit_400m,
                    min(d) FILTER(WHERE category='transit') nearest_transit_m,
                    count(*) FILTER(WHERE competitor)::int competitors_400m,
                    count(*) FILTER(WHERE competitor AND verify_status='confirmed_open')::int verified_competitors,
                    COALESCE(jsonb_agg(jsonb_build_object('osm_id',osm_id,'brand',brand,
                        'distance_m',d,'verify_status',verify_status,'observed_at',observed_at) ORDER BY osm_id)
                        FILTER(WHERE competitor),'[]'::jsonb) competitors
                FROM (SELECT *,category='cafe' AND in_radius AND NOT(osm_id=ANY(%s))
                    AND NOT(lower(btrim(COALESCE(brand,'')))=ANY(%s)) competitor
                    FROM (SELECT p.*,ST_Distance(p.geom::geography,g.representative_point::geography) d,
                        ST_DWithin(p.geom::geography,g.representative_point::geography,400) in_radius
                        FROM pois p WHERE p.source_id='osm_pois' AND p.verify_status NOT IN ('closed','invalid')
                        AND ST_DWithin(p.geom::geography,g.representative_point::geography,800)) distances) candidates
            ) p
            CROSS JOIN LATERAL (
                SELECT min(ST_Distance(r.geom::geography,g.representative_point::geography)) nearest_road_m
                FROM roads r WHERE r.source_id='osm_roads' AND r.highway=ANY(%s)
                AND ST_DWithin(r.geom::geography,g.representative_point::geography,800)
            ) r
            WHERE g.geo_code=%s AND g.grid_version=%s ORDER BY g.cell_id""",
            (
                period,
                POPULATION_METHOD,
                poi_cov["coverage_id"] if poi_cov else None,
                road_cov["coverage_id"] if road_cov else None,
                list(excluded_ids),
                sorted({b.strip().lower() for b in excluded_brands if b.strip()}),
                sorted(MAIN_HIGHWAYS),
                ward,
                version,
            ),
        )
        rows = cursor.fetchall()
    if not rows:
        raise ValueError("Không có ô lưới của phường/phiên bản đã chọn; dựng lưới trước.")
    # Một phần raster không hợp lệ không được ngầm xem là dân số đầy đủ.
    for row in rows:
        if row["population_coverage"] != 1:
            row["population_cell"] = None
    calculate(rows)
    return {
        "ward_code": ward,
        "grid_version": version,
        "period": period,
        "method_version": METHOD,
        "population_method": POPULATION_METHOD,
        "search_radius_m": SEARCH_RADIUS,
        "parameters": {
            "poi_radius_m": 400,
            "q_weights": [0.5, 0.25, 0.25],
            "a_weights": [0.5, 0.5],
            "decay_m": 400,
            "q_fields": ["population_cell", "education_400m", "office_400m"],
            "rank": "100*(RANK-1)/(n-1); singleton=50; null excluded",
            "competitor_category": "cafe",
            "road_highways": sorted(MAIN_HIGHWAYS),
        },
        "poi_coverage": poi_cov,
        "road_coverage": road_cov,
        "excluded_ids": list(excluded_ids),
        "excluded_brands": list(excluded_brands),
        "survey_status": "not_collected",
        "sample_size": 0,
        "cells": rows,
        "limitations": [
            "Khoảng cách đường chim bay, không phải tuyến đi bộ.",
            "Đối thủ chỉ gồm amenity=cafe; nguồn OSM không bảo đảm mọi cơ sở thực tế.",
            "Kỳ dân số và thời điểm snapshot OSM khác nhau; xem metadata nguồn.",
            "Q/A/C là đầu vào thiết kế, chưa phải điểm S hoặc phân loại độ tin cậy.",
        ],
    }


def save(conn: psycopg.Connection, report: dict[str, Any]) -> None:
    """Chỉ lưu phương án gốc; phương án loại chuỗi dùng compute để kiểm chứng riêng."""
    if report["excluded_ids"] or report["excluded_brands"]:
        raise ValueError("Phương án loại đối thủ chỉ dùng xem trước; không ghi đè dữ liệu gốc.")
    source = f"grid-inputs:{report['ward_code']}:{report['grid_version']}:{METHOD}"
    shared = {key: value for key, value in report.items() if key != "cells"}
    conn.execute(
        """INSERT INTO sources(source_id,name,geo_level,note,accessed_at)
        VALUES (%s,'Đầu vào Q/A/C theo ô lưới','lưới 250 m',%s,CURRENT_TIMESTAMP)
        ON CONFLICT(source_id) DO UPDATE SET note=EXCLUDED.note,accessed_at=CURRENT_TIMESTAMP""",
        (source, json.dumps(shared, ensure_ascii=False)),
    )
    for row in report["cells"]:
        conn.execute(
            """INSERT INTO grid_metrics(cell_id,grid_version,period,method_version,population_cell,
            population_coverage,education_400m,office_400m,transit_400m,nearest_road_m,nearest_transit_m,
            competitors_400m,verified_competitors,source_id,metadata)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
            ON CONFLICT(cell_id,grid_version,period,method_version) DO UPDATE SET
            population_cell=EXCLUDED.population_cell,population_coverage=EXCLUDED.population_coverage,
            education_400m=EXCLUDED.education_400m,office_400m=EXCLUDED.office_400m,
            transit_400m=EXCLUDED.transit_400m,nearest_road_m=EXCLUDED.nearest_road_m,
            nearest_transit_m=EXCLUDED.nearest_transit_m,competitors_400m=EXCLUDED.competitors_400m,
            verified_competitors=EXCLUDED.verified_competitors,metadata=EXCLUDED.metadata""",
            (
                row["cell_id"],
                report["grid_version"],
                report["period"],
                METHOD,
                *(
                    row[k]
                    for k in (
                        "population_cell",
                        "population_coverage",
                        "education_400m",
                        "office_400m",
                        "transit_400m",
                        "nearest_road_m",
                        "nearest_transit_m",
                        "competitors_400m",
                        "verified_competitors",
                    )
                ),
                source,
                json.dumps({**shared, **row}, ensure_ascii=False),
            ),
        )
        for indicator, value in row["values"].items():
            conn.execute(
                """INSERT INTO indicator_values(indicator_id,geo_code,geography_version,period,value,
                unit,source_id,observation_status,quality_flag) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT(indicator_id,geo_code,period,source_id) DO UPDATE SET
                geography_version=EXCLUDED.geography_version,value=EXCLUDED.value,unit=EXCLUDED.unit,
                observation_status=EXCLUDED.observation_status,quality_flag=EXCLUDED.quality_flag""",
                (
                    indicator,
                    row["cell_id"],
                    report["grid_version"],
                    report["period"],
                    value,
                    "chỉ số không đơn vị",
                    source,
                    "observed" if indicator in ("a_raw", "c_raw") and value is not None else "modeled",
                    row["quality"][indicator],
                ),
            )
