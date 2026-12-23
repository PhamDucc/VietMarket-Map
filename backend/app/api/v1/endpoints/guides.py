"""Opt-in itinerary hints, isolated from market statistics and address search."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query

from app.db.session import query_one
from app.repositories.layers import feature_page
from app.services.pois import BadRequest, parse_bbox

router = APIRouter(prefix="/companies/guides", tags=["companies"])
Tier = Literal["F", "G", "Q"]
Notice = "F là điểm đại diện tuyến ngắn. G là lối vào. Q là ứng viên cần kiểm tra. Không dùng các lớp này làm địa chỉ doanh nghiệp."


def select_guides(
    tier: list[Tier], ward: str | None, q: str, bbox: str | None, recovered: bool
) -> tuple[str, list[Any]]:
    filters = [
        "g.tier=ANY(%s)",
        "s.review='pending'",
        """NOT EXISTS (SELECT 1 FROM company_locations v WHERE v.review='verified'
        AND v.registration_code=s.registration_code AND v.address_norm=s.address_norm AND v.address_norm<>'')""",
        """NOT EXISTS (SELECT 1 FROM company_map_evidence e WHERE e.site_id=g.site_id AND e.tier IN ('A','B','C','I'))""",
        """NOT EXISTS (SELECT 1 FROM company_map_extension x WHERE x.site_id=g.site_id)""",
    ]
    args: list[Any] = [tier]
    if not recovered:
        filters.append("NOT g.recovered")
    if ward:
        filters.append("g.ward_code=%s")
        args.append(ward)
    if term := q.strip():
        filters.append("""(s.site_id=%s OR s.registration_code=%s OR
           strpos(unaccent(lower(concat_ws(' ',s.name,s.address,g.label))),unaccent(lower(%s)))>0)""")
        args.extend([term, term.replace("-", ""), term])
    try:
        bounds = parse_bbox(bbox)
    except BadRequest as exc:
        raise HTTPException(400, str(exc)) from exc
    if bounds:
        filters.append("ST_Intersects(g.geom,ST_MakeEnvelope(%s,%s,%s,%s,4326))")
        args.extend(bounds)
    return (
        """SELECT g.tier||'/'||g.site_id AS id,g.site_id,s.name,s.address,g.tier,g.label,g.method,
              g.ward_code,g.geom,g.recovered,g.length_m,g.footprints,g.span_m,g.attribution,g.osm_ids,g.way_ids,
              false AS verified,false AS is_address,true AS requires_confirmation,
              CASE WHEN g.tier='F' THEN ST_AsGeoJSON(g.route)::jsonb END AS route
              FROM company_guides g JOIN company_locations s USING(site_id) WHERE """
        + " AND ".join(filters),
        args,
    )


@router.get("")
def guides(
    tier: Annotated[list[Tier] | None, Query()] = None,
    ward: str | None = None,
    q: str = "",
    bbox: str | None = None,
    include_recovered: bool = False,
    limit: int = Query(500, ge=1, le=2000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    sql, args = select_guides(tier or ["F", "G"], ward, q, bbox, include_recovered)
    return {**feature_page(sql, args, limit, offset), "note": Notice}


@router.get("/coverage")
def coverage(
    tier: Annotated[list[Tier] | None, Query()] = None,
    ward: str | None = None,
    q: str = "",
    bbox: str | None = None,
    include_recovered: bool = False,
) -> dict[str, Any]:
    sql, args = select_guides(tier or ["F", "G"], ward, q, bbox, include_recovered)
    row = query_one(
        f"""WITH guide AS MATERIALIZED ({sql}), groups AS (
          SELECT tier,count(*) AS sites,count(DISTINCT ST_AsBinary(geom)) AS positions,
          count(*) FILTER(WHERE recovered) AS recovered,count(*) FILTER(WHERE footprints>0) AS with_footprints
          FROM guide GROUP BY tier)
          SELECT count(DISTINCT site_id) AS distinct_sites,count(*) AS features,
          count(DISTINCT ST_AsBinary(geom)) AS positions,
          coalesce((SELECT jsonb_agg(to_jsonb(groups) ORDER BY tier) FROM groups),'[]'::jsonb) AS tiers FROM guide""",
        args,
    )
    assert row is not None
    return {**row, "note": Notice}
