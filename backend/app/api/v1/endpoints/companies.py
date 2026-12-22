from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query

from app.db.session import query, query_one
from app.repositories.company_index import DIRECTORY
from app.repositories.layers import feature_page
from app.services.address_parts import unique_names
from app.services.industry import industry_hints
from app.services.locality import communes, historic_names, locality
from app.services.market_area import WARD_SQL
from app.services.pois import BadRequest, parse_bbox

router = APIRouter(prefix="/companies", tags=["companies"])

MapTier = Literal["V", "A", "B", "C", "I", "E", "N", "R", "Z"]


@router.get("/industries", summary="Gợi ý phân loại cho hồ sơ thiếu ngành")
def industries(
    site_id: str | None = None, limit: int = Query(50, ge=1, le=250), offset: int = Query(0, ge=0)
) -> dict[str, Any]:
    return industry_hints(site_id, limit, offset)


@router.get("/address-context", summary="Đối chiếu địa bàn cũ và địa chỉ hiện tại theo mã hồ sơ")
def address_context(site_id: str = Query(min_length=1, max_length=100)) -> dict[str, Any]:
    row = query_one(
        f"""WITH d AS ({DIRECTORY})
        SELECT site_id,address,ward_code,tier FROM d
        WHERE site_id=%s AND NOT shadowed AND review <> 'rejected'""",
        (site_id,),
    )
    if not row:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    current = unique_names(
        {
            w["name"]: w["geo_code"]
            for w in query(f"WITH wards AS ({WARD_SQL}) SELECT name,geo_code FROM wards")
        }
    )
    historic = historic_names()
    match = locality(row["address"] or "", current, historic)
    suggested = match[0] if match and match[0] in current.values() else None
    conflict = bool(suggested and row["ward_code"] and suggested != row["ward_code"])
    return {
        **row,
        "suggested_ward": suggested if not conflict else None,
        "text_ward": suggested,
        "has_address_point": row["tier"] in ("V", "A", "B", "C", "I", "E"),
        "conflict": conflict,
        "basis": match[1] if match and suggested else None,
        "historic_index": bool(historic),
        "requires_confirmation": True,
        "source": "Danh bạ Hà Nội / © OpenStreetMap contributors, ODbL / VN-2025",
        "note": "Tên địa bàn cũ có thể trùng hoặc bị chia tách. Kết quả chỉ để đối chiếu địa bàn.",
    }


@router.get("/communes", summary="Tối đa năm hồ sơ tham khảo mỗi xã Hà Nội")
def commune_examples() -> dict[str, Any]:
    return communes()


@router.get("/map", summary="Vị trí đã duyệt và lớp đối chiếu OSM theo độ chính xác")
def company_map(
    tier: Annotated[list[MapTier] | None, Query()] = None,
    ward: str | None = None,
    q: str = "",
    kind: str | None = None,
    industry: str | None = None,
    bbox: str | None = None,
    limit: int = Query(500, ge=1, le=2000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """Repeat tier to select layers. Defaults to V, A and B. R returns road lines.
    I and E are estimates (E is only returned when requested). N and Z are reference landmarks.
    Only V is verified.
    """
    sql, args = _map_rows(tier or ["V", "A", "B"], ward, q, kind, industry, bbox)
    return feature_page(sql, args, limit, offset)


def _map_rows(
    tiers: list[MapTier], ward: str | None, q: str, kind: str | None, industry: str | None, bbox: str | None
) -> tuple[str, list[Any]]:
    include_e = "E" in tiers
    terms = ["t.tier=ANY(%s)"]
    args: list[Any] = [tiers]
    if ward:
        terms.append("""(t.ward_code=%s OR (t.tier='R' AND t.ward_code IS NULL AND EXISTS (
            SELECT 1 FROM admin_units a WHERE a.geo_code=%s AND a.level='xa_phuong'
            AND a.parent_code='01' AND ST_Intersects(a.geom,t.geom))))""")
        args.extend([ward, ward])
    for col, value in (("kind", kind), ("industry", industry)):
        if value:
            terms.append(f"t.{col}=%s")
            args.append(value)
    if text := q.strip():
        terms.append("""(strpos(unaccent(lower(t.name)),unaccent(lower(%s)))>0 OR
                    strpos(unaccent(lower(t.address)),unaccent(lower(%s)))>0 OR
                    t.registration_code=%s OR t.id=%s)""")
        args.extend([text, text, text.replace("-", ""), text])
    try:
        bounds = parse_bbox(bbox)
    except BadRequest as exc:
        raise HTTPException(400, str(exc)) from exc
    if bounds:
        terms.append("ST_Intersects(t.geom,ST_MakeEnvelope(%s,%s,%s,%s,4326))")
        args.extend(bounds)
    pending_guard = """s.review='pending' AND NOT EXISTS (
              SELECT 1 FROM company_locations v WHERE v.review='verified'
              AND v.registration_code=s.registration_code AND v.address_norm=s.address_norm
              AND v.address_norm<>'')"""
    evidence_guard = (
        """ AND NOT (e.tier IN ('N','R','Z') AND EXISTS (
              SELECT 1 FROM company_map_extension x WHERE x.site_id=e.site_id))"""
        if include_e
        else ""
    )
    extension_union = (
        f""" UNION ALL
           SELECT s.site_id,s.site_id,s.name,s.address,s.registration_code,s.industry,s.kind,
               s.review,false,x.tier,x.method,x.label,x.ward_code,x.attribution,x.geom,x.osm_ids,
               x.reason,x.distance_m,x.span_m,x.historic_id,x.street_id
           FROM company_map_extension x JOIN company_locations s USING(site_id)
           WHERE {pending_guard} AND NOT EXISTS (
              SELECT 1 FROM company_map_evidence e WHERE e.site_id=x.site_id
              AND e.tier IN ('A','B','C','I'))"""
        if include_e
        else ""
    )
    # Current reviews always win. Pending map evidence never enters company_locations.geom.
    return (
        f"""SELECT * FROM (
           SELECT s.site_id AS id,s.site_id,s.name,s.address,s.registration_code,s.industry,s.kind,
               s.review,true AS verified,'V'::text AS tier,'reviewed'::text AS method,
               s.address AS label,s.ward_code,s.attribution,s.geom,ARRAY[]::text[] AS osm_ids,
               NULL::text AS reason,NULL::float8 AS distance_m,NULL::float8 AS span_m,
               NULL::bigint AS historic_id,NULL::bigint AS street_id
           FROM company_locations s WHERE s.review='verified'
           UNION ALL
           SELECT s.site_id,s.site_id,s.name,s.address,s.registration_code,s.industry,s.kind,
               s.review,false,e.tier,e.method,e.label,e.ward_code,e.attribution,e.geom,e.osm_ids,
               e.reason,e.distance_m,e.span_m,e.historic_id,e.street_id
           FROM company_map_evidence e JOIN company_locations s USING(site_id)
           WHERE {pending_guard}{evidence_guard}{extension_union}
        ) t WHERE """
        + " AND ".join(terms),
        args,
    )


@router.get("/map/coverage", summary="Số hồ sơ và số vị trí phân biệt của từng lớp bản đồ")
def map_coverage(
    ward: str | None = None,
    q: str = "",
    kind: str | None = None,
    industry: str | None = None,
    bbox: str | None = None,
    include_extended: bool = False,
) -> dict[str, Any]:
    """Count all map tiers once per site. Lines without a single ward stay in a null bucket."""
    tiers_to_query: list[MapTier] = (
        ["V", "A", "B", "C", "I", "E", "N", "R", "Z"]
        if include_extended
        else ["V", "A", "B", "C", "I", "N", "R", "Z"]
    )
    address_tiers = "'V','A','B','C','I','E'" if include_extended else "'V','A','B','C','I'"
    extended_tier_json = ", 'E',count(*) FILTER(WHERE tier='E')" if include_extended else ""
    sql, args = _map_rows(tiers_to_query, ward, q, kind, industry, bbox)
    row = query_one(
        f"""WITH evidence AS ({sql}), grouped AS (
        SELECT GROUPING(ward_code) AS overall,ward_code,count(*) AS sites,
            count(*) FILTER(WHERE tier IN ('V','A','B')) AS default_sites,
            count(DISTINCT ST_AsBinary(geom)) FILTER(WHERE tier IN ('V','A','B')) AS default_positions,
            count(*) FILTER(WHERE tier IN ({address_tiers})) AS address_sites,
            count(DISTINCT ST_AsBinary(geom)) FILTER(WHERE tier IN ({address_tiers})) AS address_positions,
            count(*) FILTER(WHERE tier IN ('N','Z','R')) AS reference_sites,
            jsonb_build_object(
                'V',count(*) FILTER(WHERE tier='V'), 'A',count(*) FILTER(WHERE tier='A'),
                'B',count(*) FILTER(WHERE tier='B'), 'C',count(*) FILTER(WHERE tier='C'),
                'I',count(*) FILTER(WHERE tier='I'){extended_tier_json},
                'N',count(*) FILTER(WHERE tier='N'),
                'Z',count(*) FILTER(WHERE tier='Z'), 'R',count(*) FILTER(WHERE tier='R')
            ) AS tiers
        FROM evidence GROUP BY GROUPING SETS ((),(ward_code))
    )
    SELECT (SELECT to_jsonb(g)-'overall'-'ward_code' FROM grouped g WHERE overall=1) AS summary,
           coalesce(jsonb_agg(to_jsonb(g)-'overall' ORDER BY ward_code) FILTER(WHERE overall=0),
                    '[]'::jsonb) AS by_ward
    FROM grouped g""",
        args,
    )
    assert row is not None
    return row


@router.get("")
def companies(
    q: str = "",
    ward: str | None = None,
    industry: str | None = None,
    kind: str | None = None,
    review: Literal["pending", "verified", "unmatched", "rejected"] | None = None,
    bbox: str | None = None,
    limit: int = Query(100, ge=1, le=2000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    terms = ["true"]
    args: list[Any] = []
    if q.strip():
        terms.append(
            "(strpos(unaccent(lower(name)),unaccent(lower(%s)))>0 OR strpos(unaccent(lower(address)),unaccent(lower(%s)))>0 OR registration_code=%s OR site_id=%s)"
        )
        args.extend([q.strip(), q.strip(), q.strip().replace("-", ""), q.strip()])
    for col, value in (("ward_code", ward), ("kind", kind), ("review", review), ("industry", industry)):
        if value:
            terms.append(col + "=%s")
            args.append(value)
    try:
        bounds = parse_bbox(bbox)
    except BadRequest as e:
        raise HTTPException(400, str(e)) from e
    if bounds:
        terms.append("ST_Intersects(geom,ST_MakeEnvelope(%s,%s,%s,%s,4326))")
        args.extend(bounds)
    return feature_page(
        """SELECT site_id AS id,tax_code,registration_code,name,kind,address,industry,status,
                       review,ward_code,poi_id,attribution,imported_at,geom FROM company_locations WHERE """
        + " AND ".join(terms),
        args,
        limit,
        offset,
    )


@router.get("/coverage")
def coverage(ward: str | None = None) -> dict[str, Any]:
    row = query_one(
        """SELECT count(*) AS sites,count(DISTINCT tax_code) AS identified_companies,
                    count(DISTINCT nullif(address_norm,'')) AS addresses,
                    count(*) FILTER (WHERE review='verified') AS verified,
                    count(*) FILTER (WHERE review='pending') AS pending,
                    count(*) FILTER (WHERE review='unmatched') AS unmatched,
                    count(*) FILTER (WHERE review='rejected') AS rejected,
                    count(*) FILTER (WHERE ward_code IS NULL) AS unassigned,
                    avg((review='verified')::int)::float8 AS verified_share
                    FROM company_locations WHERE (%s::text IS NULL OR ward_code=%s)""",
        (ward, ward),
    )
    assert row is not None
    return row


@router.get("/candidates", summary="Lớp tọa độ tham khảo chưa được duyệt")
def address_candidates(
    provider: Literal["osm", "wemap"] | None = None,
    ward: str | None = None,
    site_id: str | None = None,
    method: str | None = None,
    industry: str | None = None,
    kind: str | None = None,
    bbox: str | None = None,
    limit: int = Query(100, ge=1, le=2000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    terms = [
        "s.review='pending'",
        """NOT EXISTS (SELECT 1 FROM company_locations v
        WHERE v.review='verified' AND v.registration_code=s.registration_code
        AND v.address_norm=s.address_norm AND v.address_norm<>'')""",
    ]
    args: list[Any] = []
    for key, value in (
        ("c.provider", provider),
        ("c.ward_code", ward),
        ("c.site_id", site_id),
        ("c.method", method),
        ("s.industry", industry),
        ("s.kind", kind),
    ):
        if value:
            terms.append(key + "=%s")
            args.append(value)
    try:
        bounds = parse_bbox(bbox)
    except BadRequest as e:
        raise HTTPException(400, str(e)) from e
    if bounds:
        terms.append("ST_Intersects(c.geom,ST_MakeEnvelope(%s,%s,%s,%s,4326))")
        args.extend(bounds)
    return feature_page(
        """SELECT c.id,c.site_id,c.external_id,c.provider,c.method,c.ward_code,c.attribution,
      c.label,c.geom,s.name,s.address,s.review,false AS verified
      FROM address_candidates c JOIN company_locations s USING(site_id) WHERE """
        + " AND ".join(terms),
        args,
        limit,
        offset,
    )


@router.get("/enrichment", summary="Dữ liệu bổ sung để rà soát, không cập nhật tọa độ gốc")
def enrichment(
    site_id: str | None = None, limit: int = Query(50, ge=1, le=250), offset: int = Query(0, ge=0)
) -> dict[str, Any]:
    # Same registration for metadata, same unambiguous address for suggestions only.
    rows = query(
        f"""WITH directory AS ({DIRECTORY}), d AS MATERIALIZED (
       SELECT * FROM directory WHERE NOT shadowed AND review <> 'rejected'), reg AS (
        SELECT registration_code, min(nullif(trim(industry),'')) AS suggested_industry
        FROM d WHERE registration_code <> '' GROUP BY registration_code
        HAVING count(DISTINCT nullif(lower(trim(industry)),''))=1
    ), shared AS (
        SELECT address_norm, count(*) AS sites, count(DISTINCT ST_AsBinary(point_geom)) AS positions,
           min(ST_X(point_geom)) AS lng, min(ST_Y(point_geom)) AS lat,
           min(ward_code) FILTER (WHERE point_geom IS NOT NULL) AS point_ward
        FROM d WHERE address_norm<>'' GROUP BY address_norm
    ), pool AS (
        SELECT d.site_id,d.name,d.address,d.registration_code,d.tier,d.ward_code,d.industry,
            CASE WHEN coalesce(trim(d.industry),'')='' THEN reg.suggested_industry END AS suggested_industry,
            coalesce(s.sites,0) AS shared_sites,coalesce(s.positions,0) AS positions,
            CASE WHEN s.positions=1 AND d.point_geom IS NULL AND d.review='pending'
             AND (d.ward_code IS NULL OR d.ward_code=s.point_ward)
             THEN jsonb_build_object('lng',s.lng,'lat',s.lat,'ward',s.point_ward,
                 'method','shared_address','verified',false) END AS candidate
        FROM d LEFT JOIN shared s USING(address_norm) LEFT JOIN reg USING(registration_code)
        WHERE NOT d.shadowed AND (%s::text IS NULL OR d.site_id=%s)
    )
    SELECT * FROM pool WHERE %s::text IS NOT NULL OR candidate IS NOT NULL OR suggested_industry IS NOT NULL
       OR positions>1
    ORDER BY (candidate IS NOT NULL) DESC,shared_sites DESC,site_id LIMIT %s OFFSET %s""",
        (site_id, site_id, site_id, limit + 1, offset),
    )
    return {
        "results": rows[:limit],
        "has_more": len(rows) > limit,
        "note": "Chỉ rà soát. Địa chỉ trùng không chứng minh cùng doanh nghiệp, nhiều vị trí cần kiểm tra.",
    }
