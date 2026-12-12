"""Truy vấn điểm quan tâm: quán, trường, văn phòng, giao thông."""

from collections.abc import Sequence
from typing import Any

from app.db.session import Row, query

CATEGORIES = ("cafe", "education", "office", "transit")


def in_bbox(
    bbox: tuple[float, float, float, float] | None, categories: Sequence[str] | None, limit: int
) -> list[Row]:
    where: list[str] = ["true"]
    params: list[Any] = []
    if bbox:
        where.append("geom && ST_MakeEnvelope(%s,%s,%s,%s,4326)")
        params += list(bbox)
    if categories is not None:
        where.append("category = ANY(%s)")
        params.append(list(categories))
    return query(
        f"""SELECT id, name, category, verified, source_id,
                            ST_X(geom) AS lng, ST_Y(geom) AS lat
                     FROM pois WHERE {" AND ".join(where)} ORDER BY id LIMIT %s""",
        [*params, limit],
    )


def count_in_polygon(geojson: str) -> list[Row]:
    return query(
        """
        WITH g AS (SELECT ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)) AS geom)
        SELECT p.category, count(*)::int AS n FROM pois p, g
        WHERE ST_Intersects(p.geom, g.geom) GROUP BY p.category""",
        (geojson,),
    )
