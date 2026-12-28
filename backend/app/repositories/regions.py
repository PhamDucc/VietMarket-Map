"""Truy vấn địa bàn hành chính (bảng admin_units, view area_overview)."""

from collections.abc import Sequence

from app.db.session import Row, query, query_one
from app.repositories.company_index import DIRECTORY


def overview(codes: Sequence[str] | None = None) -> list[Row]:
    if codes:
        return query(
            "SELECT * FROM area_overview WHERE level IN ('xa_phuong','demo') AND geo_code = ANY(%s) ORDER BY name",
            (list(codes),),
        )
    return query("SELECT * FROM area_overview WHERE level IN ('xa_phuong','demo') ORDER BY name")


def with_geometry(level: str | None = None, parent: str | None = None) -> list[Row]:
    """Ranh giới để vẽ, không dùng để đo.

    Cấp tỉnh và cả nước chỉ xem khi thu nhỏ nên giản lược khoảng 100 m; để chi tiết như xã, phường thì
    hai cấp này chiếm phần lớn dung lượng tải. Mọi đảo đều được giữ.
    """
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
        SELECT o.*, CASE WHEN o.level IN ('tinh','quoc_gia')
            THEN ST_AsGeoJSON(ST_SimplifyPreserveTopology(a.geom, 0.001), 4)
            ELSE ST_AsGeoJSON(ST_SimplifyPreserveTopology(a.geom, 0.00003), 5) END::json AS geometry
        FROM area_overview o JOIN admin_units a USING (geo_code)
        WHERE {" AND ".join(where)}
        ORDER BY o.name""",
        params,
    )


def get(geo_code: str) -> Row | None:
    return query_one("SELECT * FROM area_overview WHERE geo_code = %s", (geo_code,))


def parents(geo_code: str) -> list[Row]:
    """Các cấp phía trên, từ cao xuống thấp."""
    return query(
        """
        WITH RECURSIVE up AS (
          SELECT parent_code, 1 AS step FROM admin_units WHERE geo_code = %s
          UNION ALL
          SELECT a.parent_code, up.step + 1 FROM admin_units a JOIN up ON a.geo_code = up.parent_code
          WHERE up.step < 5)
        SELECT a.geo_code, a.name, a.level FROM up JOIN admin_units a ON a.geo_code = up.parent_code
        ORDER BY up.step DESC""",
        (geo_code,),
    )


def children(geo_code: str) -> Row | None:
    """Cấp ngay bên dưới và số địa bàn đã nạp; None khi chưa nạp cấp nào."""
    return query_one(
        "SELECT level, count(*)::int AS total FROM admin_units WHERE parent_code = %s GROUP BY level",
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


def search(q: str, limit: int, kind: str = "region", extended: bool = False) -> list[Row]:
    return query(
        f"""
        WITH directory AS ({DIRECTORY}), catalog AS (
          SELECT 'region' kind,geo_code AS id,geo_code,name,geom,NULL::text registration,
                 NULL::text address,NULL::text tier,NULL::text method,NULL::text source FROM admin_units
          UNION ALL SELECT 'road',osm_id::text,NULL,name,geom,NULL,NULL,NULL,NULL,NULL FROM road_segments
          UNION ALL SELECT 'poi',id::text,NULL,name,geom,NULL,NULL,NULL,NULL,NULL FROM pois
          UNION ALL SELECT 'company',site_id,ward_code,name,
            CASE WHEN tier IN ('V','A','B') OR %(extended)s THEN point_geom END,
            registration_code,address,tier,method,source FROM directory WHERE NOT shadowed AND review <> 'rejected'
        ), matches AS (
          SELECT *, ST_PointOnSurface(geom) AS pt,
            lower(id)=lower(%(q)s) OR COALESCE(registration=%(tax)s,false) AS exact
          FROM catalog WHERE (%(kind)s='all' OR kind=%(kind)s))
        SELECT kind,id,geo_code,coalesce(name,id) name,ST_X(pt) lng,ST_Y(pt) lat,
          CASE WHEN kind='company' THEN id END site_id,address,tier,method,source,
          coalesce(tier='V',false) AS verified
        FROM matches WHERE exact OR strpos(unaccent(lower(name)),unaccent(lower(%(q)s)))>0
          OR strpos(unaccent(lower(address)),unaccent(lower(%(q)s)))>0
        ORDER BY exact DESC, CASE WHEN %(kind)s='all' THEN row_number() over(partition by kind order by exact desc, (unaccent(lower(name))=unaccent(lower(%(q)s))) desc,name,id) ELSE 0 END, (kind='region') DESC, (unaccent(lower(name))=unaccent(lower(%(q)s))) DESC,
          name,kind,id LIMIT %(limit)s""",
        {"kind": kind, "q": q, "tax": q.replace("-", ""), "limit": limit, "extended": extended},
    )


def hanoi_population() -> Row | None:
    return query_one("""SELECT sum(p.value)::float8 AS population FROM admin_units a
       JOIN indicator_values p USING (geo_code,geography_version)
       WHERE a.parent_code='01' AND a.level='xa_phuong' AND a.geography_version='VN-2025'
       AND p.indicator_id='population' AND p.source_id='hn_plan' AND p.period='2025'
       HAVING count(*)=126 AND count(distinct a.geo_code)=126 AND count(p.value)=126""")
