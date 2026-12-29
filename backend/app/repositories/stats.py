"""Thống kê chung và ước tính dân số trong một vùng vẽ tay."""

from app.db.session import Row, query, query_one


def overview_counts() -> Row:
    row = query_one("""
        SELECT (SELECT count(*) FROM admin_units)::int AS n_areas,
               (SELECT count(*) FROM pois)::int AS n_pois,
               (SELECT min(observed_at) FROM pois) AS poi_from,
               (SELECT max(observed_at) FROM pois) AS poi_to,
               EXISTS (SELECT 1 FROM admin_units WHERE source_id = 'demo')
                 OR EXISTS (SELECT 1 FROM indicator_values WHERE observation_status = 'demo') AS has_demo,
                 EXISTS (SELECT 1 FROM companies) AS has_companies,
               (SELECT count(*) FROM indicator_values WHERE indicator_id = 'population')::int AS n_population""")
    assert row is not None
    return row


def all_sources() -> list[Row]:
    return query("SELECT source_id, name, license, geo_level, url, note FROM sources ORDER BY source_id")


def population_in_polygon(geojson: str) -> Row | None:
    """Dân số ước tính theo tỷ lệ diện tích giao với từng địa bàn."""
    return query_one(
        """
        WITH g AS (SELECT ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)) AS geom)
        SELECT sum(o.population * ST_Area(ST_Intersection(a.geom, g.geom)::geography)
                   / NULLIF(ST_Area(a.geom::geography), 0))::float8 AS pop_est,
               count(*) FILTER (WHERE o.population IS NULL)::int AS n_missing,
               count(*)::int AS n_wards,
               ST_Area(g.geom::geography)::float8 / 1e6 AS area_km2
        FROM g JOIN admin_units a ON (a.level='xa_phuong' OR (a.level='demo' AND NOT EXISTS (SELECT 1 FROM admin_units real_ward WHERE real_ward.level='xa_phuong'))) AND ST_Intersects(a.geom, g.geom) AND NOT ST_Touches(a.geom, g.geom)
        JOIN area_overview o USING (geo_code)
        GROUP BY g.geom""",
        (geojson,),
    )


def polygon_area_km2(geojson: str) -> float | None:
    row = query_one(
        "SELECT ST_Area(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326))::geography)::float8"
        " / 1e6 AS km2",
        (geojson,),
    )
    return row["km2"] if row else None


def has_direct_demand() -> bool:
    """Có địa bàn nào có chỉ số nhu cầu ghi nhận trực tiếp hay không."""
    return query_one("SELECT 1 AS ok FROM area_overview WHERE demand_index IS NOT NULL LIMIT 1") is not None
