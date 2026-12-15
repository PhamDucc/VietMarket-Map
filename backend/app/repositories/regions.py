"""Truy vấn địa bàn hành chính (bảng admin_units, view area_overview)."""

from collections.abc import Sequence

from app.db.session import Row, query, query_one

# Đếm điểm đã nạp không chứng minh nguồn phủ đủ cả tỉnh/phường.
POI_COVERAGE = """CASE
    WHEN EXISTS (SELECT 1 FROM data_coverage c WHERE c.layer='pois' AND c.status='complete'
                 AND ST_Covers(c.geom,a.geom)) THEN 'complete'
    WHEN EXISTS (SELECT 1 FROM data_coverage c WHERE c.layer='pois' AND c.status IN ('complete','partial')
                 AND ST_Intersects(c.geom,a.geom)) THEN 'partial'
    ELSE 'unknown' END AS poi_coverage_status"""

# Chỉ tỉnh/VN đọc cùng snapshot được loader công bố. Phường giữ nguồn riêng,
# không lấy số tỉnh thay cho dân số địa phương hoặc chọn năm mới nhất từng tỉnh.
SNAPSHOT_FROM = """FROM area_overview o JOIN admin_units a USING(geo_code)
    LEFT JOIN LATERAL (
        SELECT i.period,i.source_id,i.quality_flag::jsonb meta FROM indicator_values i
        WHERE i.geo_code='VN' AND i.indicator_id='population'
          AND i.source_id LIKE 'province_sum:%%'
        ORDER BY i.period DESC,i.source_id LIMIT 1
    ) cohort ON true
    LEFT JOIN LATERAL (
        SELECT p.value::float8 population,p.observation_status,p.source_id,p.quality_flag,p.geography_version,p.unit
        FROM indicator_values p WHERE p.indicator_id='population' AND p.geo_code=a.geo_code
          AND p.period=cohort.period AND p.geography_version=a.geography_version
          AND ((a.level='quoc_gia' AND p.source_id=cohort.source_id)
            OR (a.level='tinh' AND p.source_id=cohort.meta->>'component_source'
                AND (cohort.meta->'included_codes') ? a.geo_code))
    ) chosen ON true"""
REGION_SELECT = f"""o.geo_code,o.name,o.level,o.geography_version,o.area_km2,o.lng,o.lat,
    o.n_cafe,o.n_education,o.n_office,o.n_transit,o.n_poi,o.n_verified,o.demand_index,
    a.parent_code,a.valid_from,{POI_COVERAGE},
    CASE WHEN a.level IN ('tinh','quoc_gia') THEN chosen.population ELSE o.population END AS population,
    CASE WHEN a.level IN ('tinh','quoc_gia') THEN chosen.observation_status ELSE o.pop_status END AS pop_status,
    CASE WHEN a.level IN ('tinh','quoc_gia') THEN cohort.period ELSE o.pop_period END AS pop_period,
    CASE WHEN a.level IN ('tinh','quoc_gia') THEN chosen.source_id ELSE o.pop_source END AS pop_source,
    CASE WHEN a.level IN ('tinh','quoc_gia') THEN chosen.unit ELSE 'người' END AS pop_unit,
    a.level AS pop_level,
    CASE WHEN a.level IN ('tinh','quoc_gia') THEN chosen.quality_flag END AS pop_quality_flag,
    CASE WHEN a.level IN ('tinh','quoc_gia') THEN chosen.geography_version ELSE a.geography_version END AS pop_geography_version"""


def overview(codes: Sequence[str] | None = None) -> list[Row]:
    if codes:
        return query(
            f"SELECT {REGION_SELECT} {SNAPSHOT_FROM} WHERE o.geo_code=ANY(%s) ORDER BY o.name", (list(codes),)
        )
    return query(f"SELECT {REGION_SELECT} {SNAPSHOT_FROM} ORDER BY o.name")


def with_geometry(level: str | None = None, parent: str | None = None) -> list[Row]:
    where: list[str] = ["true"]
    params: list[str] = []
    if level:
        where.append("o.level = %s")
        params.append(level)
    if parent:
        where.append("a.parent_code = %s")
        params.append(parent)
    return query(
        f"""
        SELECT {REGION_SELECT},
               ST_AsGeoJSON(ST_SimplifyPreserveTopology(a.geom, 0.00003))::json AS geometry
        {SNAPSHOT_FROM}
        WHERE {" AND ".join(where)}
        ORDER BY o.name""",
        params,
    )


def get(geo_code: str) -> Row | None:
    return query_one(
        f"SELECT {REGION_SELECT} {SNAPSHOT_FROM} WHERE o.geo_code = %s",
        (geo_code,),
    )


def sources_for(geo_code: str) -> list[Row]:
    return query(
        """
        SELECT DISTINCT s.source_id, s.name, s.license, s.geo_level, s.url FROM sources s
        WHERE s.source_id IN (SELECT source_id FROM admin_units WHERE geo_code = %s)
           OR s.source_id IN (SELECT source_id FROM indicator_values WHERE geo_code = %s)
           OR s.source_id IN (SELECT p.source_id FROM pois p JOIN admin_units a
                              ON ST_Contains(a.geom, p.geom) WHERE a.geo_code = %s)
        ORDER BY s.source_id""",
        (geo_code, geo_code, geo_code),
    )


def search(q: str, limit: int) -> list[Row]:
    """Tìm theo tên (không phân biệt dấu) hoặc theo mã địa bàn."""
    return query(
        """
        SELECT geo_code, name, lng, lat FROM area_overview
        WHERE unaccent(lower(name)) LIKE '%%' || unaccent(lower(%(q)s)) || '%%'
           OR lower(geo_code) = lower(%(q)s)
        ORDER BY (lower(geo_code) = lower(%(q)s)) DESC,
                 (unaccent(lower(name)) LIKE unaccent(lower(%(q)s)) || '%%') DESC, name
        LIMIT %(limit)s""",
        {"q": q, "limit": limit},
    )
