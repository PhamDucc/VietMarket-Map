"""Địa bàn/ô hợp lệ và thống kê nghiên cứu tham khảo, không nội suy theo vị trí."""

from app.db.session import Row, query, query_one


def get_area(geo_code: str) -> Row | None:
    return query_one(
        """SELECT geo_code,name,level,parent_code,NULL::text grid_version
        FROM admin_units WHERE geo_code=%s AND level='xa_phuong'
        UNION ALL
        SELECT g.cell_id geo_code,g.cell_id name,'grid' level,g.geo_code parent_code,g.grid_version
        FROM grid_cell g JOIN admin_units a ON a.geo_code=g.geo_code AND a.level='xa_phuong'
        WHERE g.cell_id=%s""",
        (geo_code, geo_code),
    )


def reference_insights() -> list[Row]:
    """Giữ riêng các kỳ/phiên bản/phân nhóm; không cộng mẫu hoặc gán báo cáo cho ô."""
    return query(
        """SELECT m.source_id,s.name source_name,m.source_version,m.indicator_id,
        COALESCE(NULLIF(m.metadata->>'indicator_name',''),m.indicator_id) indicator_name,
        m.segment,m.period,m.geography_scope,m.population_scope,m.study_sample_size,
        m.denominator,m.value::float8 value,m.unit,m.method,m.source_page,m.source_url,
        m.limitations,m.metadata->>'missing_reason' missing_reason
        FROM market_insights m JOIN sources s ON s.source_id=m.source_id
        ORDER BY m.period DESC,m.source_id,m.source_version,m.indicator_id,m.segment,
                 m.geography_scope,m.population_scope"""
    )
