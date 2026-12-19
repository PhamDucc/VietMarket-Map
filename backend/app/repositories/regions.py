"""Truy vấn địa bàn hành chính (bảng admin_units, view area_overview)."""

from collections.abc import Sequence

from app.db.session import Row, query, query_one


def overview(codes: Sequence[str] | None = None) -> list[Row]:
    if codes:
        return query(
            "SELECT * FROM area_overview WHERE level IN ('xa_phuong','demo') AND geo_code = ANY(%s) ORDER BY name",
            (list(codes),),
        )
    return query("SELECT * FROM area_overview WHERE level IN ('xa_phuong','demo') ORDER BY name")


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
        SELECT o.*, ST_AsGeoJSON(ST_SimplifyPreserveTopology(a.geom, 0.00003))::json AS geometry
        FROM area_overview o JOIN admin_units a USING (geo_code)
        WHERE {" AND ".join(where)}
        ORDER BY o.name""",
        params,
    )


def get(geo_code: str) -> Row | None:
    return query_one("SELECT * FROM area_overview WHERE geo_code = %s", (geo_code,))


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
