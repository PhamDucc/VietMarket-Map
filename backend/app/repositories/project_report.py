"""Hình nền cho bản đồ trong báo cáo dự án: đường và ranh giới trong một khung."""

from collections.abc import Sequence

from app.db.session import Row, query

Box = tuple[float, float, float, float]  # tây, nam, đông, bắc


def roads(box: Box, kinds: Sequence[str]) -> list[Row]:
    return query(
        """
        WITH f AS (SELECT ST_MakeEnvelope(%s,%s,%s,%s,4326) AS env)
        SELECT r.highway, ST_AsGeoJSON(ST_Simplify(r.geom,0.00002),6)::json AS geometry
        FROM road_segments r, f WHERE r.geom && f.env AND r.highway = ANY(%s)
        ORDER BY r.osm_id""",
        (*box, list(kinds)),
    )


def boundary(geo_code: str) -> Row | None:
    rows = query(
        """SELECT ST_AsGeoJSON(geom,6)::json AS geometry, ST_XMin(geom) AS west, ST_YMin(geom) AS south,
                  ST_XMax(geom) AS east, ST_YMax(geom) AS north
           FROM admin_units WHERE geo_code = %s""",
        (geo_code,),
    )
    return rows[0] if rows else None
