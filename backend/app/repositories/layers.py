"""Shared pagination for spatial queries. The SQL fragments below are internal constants."""

from typing import Any

from app.db.session import query_one


def feature_page(sql: str, values: list[Any], limit: int, offset: int) -> dict[str, Any]:
    r = query_one(
        f"""WITH items AS MATERIALIZED ({sql}), page AS (
            SELECT * FROM items ORDER BY id LIMIT %s OFFSET %s)
         SELECT (SELECT count(*) FROM items) AS total, COALESCE(jsonb_agg(
             jsonb_build_object('type','Feature','geometry',ST_AsGeoJSON(page.geom,7)::jsonb,
             'properties',to_jsonb(page)-'geom') ORDER BY page.id),'[]'::jsonb) AS features FROM page""",
        [*values, limit, offset],
    )
    assert r is not None
    return {
        "type": "FeatureCollection",
        **r,
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(r["features"]) < r["total"],
    }


def filters(
    bbox: tuple[float, float, float, float] | None, ward: str | None, q: str | None
) -> tuple[list[str], list[Any]]:
    terms = ["true"]
    args: list[Any] = []
    if bbox:
        terms.append("ST_Intersects(t.geom,ST_MakeEnvelope(%s,%s,%s,%s,4326))")
        args.extend(bbox)
    if ward:
        terms.append(
            "EXISTS(SELECT 1 FROM admin_units a WHERE a.level='xa_phuong' AND a.geo_code=%s AND ST_Intersects(a.geom,t.geom))"
        )
        args.append(ward)
    if q and q.strip():
        terms.append("strpos(unaccent(lower(t.name)),unaccent(lower(%s)))>0")
        args.append(q.strip())
    return terms, args


def layer(
    kind: str,
    bbox: tuple[float, float, float, float] | None,
    ward: str | None,
    q: str | None,
    group: list[str] | None,
    limit: int,
    offset: int,
    *,
    alley: bool = False,
    hanoi_only: bool = False,
) -> dict[str, Any]:
    terms, args = filters(bbox, None if hanoi_only else ward, q)
    if hanoi_only:
        # Keep whole intersecting lines. Boundary-crossing roads must retain connectivity.
        code_clause = " AND a.geo_code=%s" if ward else ""
        terms.append(f"""EXISTS(SELECT FROM admin_units a WHERE a.level='xa_phuong'
            AND a.geography_version='VN-2025' AND a.parent_code='01'{code_clause}
            AND ST_Intersects(a.geom,t.geom))""")
        if ward:
            args.append(ward)
    if kind == "roads":
        # Preserve diacritics here: Ngô Quyền is a street, not a named ngõ.
        is_alley = """(coalesce(t.service='alley',false) OR
            lower(trim(coalesce(t.name,''))) ~ '^(ngõ|ngách|nghách|hẻm|kiệt)([[:space:]]|$|[0-9])')"""
        sql = f"""SELECT t.osm_id id,t.name,t.highway,t.access,t.foot,t.oneway,t.service,
                  t.source_id,t.observed_at,t.geom,{is_alley} AS alley FROM road_segments t"""
        if alley:
            terms.append(is_alley)
        category = "t.highway"
    else:
        sql = "SELECT t.id,t.name,t.category,t.verified,t.source_id,t.observed_at,t.geom FROM pois t"
        category = "t.category"
    if group is not None:
        terms.append(category + " = ANY(%s)")
        args.append(group)
    return feature_page(sql + " WHERE " + " AND ".join(terms), args, limit, offset)
