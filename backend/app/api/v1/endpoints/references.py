"""Map references and non-spatial commune samples. Neither changes address coverage."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query

from app.db.session import query_one
from app.repositories.company_index import DIRECTORY
from app.repositories.layers import feature_page
from app.services.pois import BadRequest, parse_bbox

router = APIRouter(prefix="/companies/references", tags=["companies"])
Tier = Literal["N", "Z", "T", "L"]
NOTE = "Các mốc chỉ dùng để định hướng. Mẫu theo xã không có tọa độ doanh nghiệp. Không dùng để tính cạnh tranh hoặc điểm thị trường."

# Keep extensions, new reviews and newly acquired evidence authoritative even before a refresh.
REFERENCES = """
SELECT r.site_id,s.name,s.address,s.registration_code,r.tier,r.ward_code,r.geom,r.clause,
       coalesce(r.place_name,e.label) AS label,
       CASE WHEN r.tier='L' THEN ARRAY[r.place_id] ELSE e.osm_ids END AS osm_ids,
       CASE WHEN r.tier='T' THEN e.geom END AS route,
       CASE WHEN r.tier='T' THEN round(ST_Length(ST_Scale(e.geom,103960,110720))::numeric,1) END AS length_m,
       CASE r.tier WHEN 'T' THEN 'segment_midpoint' WHEN 'L' THEN 'locality_landmark'
                   WHEN 'D' THEN 'area_sample' ELSE e.method END AS method,
       coalesce(e.attribution,'© OpenStreetMap contributors · ODbL') AS attribution
FROM company_references r JOIN company_locations s USING(site_id)
LEFT JOIN company_map_evidence e ON e.site_id=r.site_id
WHERE s.review='pending'
AND NOT EXISTS(SELECT 1 FROM company_locations v WHERE v.review='verified'
   AND v.registration_code=s.registration_code AND v.address_norm=s.address_norm AND v.address_norm<>'')
AND NOT EXISTS(SELECT 1 FROM company_guides g WHERE g.site_id=r.site_id)
AND NOT EXISTS(SELECT 1 FROM company_map_extension x WHERE x.site_id=r.site_id)
AND ((r.tier IN ('D','L') AND e.site_id IS NULL)
   OR (r.ward_code=e.ward_code AND e.tier=(CASE WHEN r.tier='T' THEN 'R' ELSE r.tier END)))
"""


@router.get("")
def references(
    tier: Annotated[list[Tier] | None, Query()] = None,
    ward: str | None = None,
    q: str = "",
    bbox: str | None = None,
    limit: int = Query(500, ge=1, le=2000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    conditions = ["tier=ANY(%s)", "geom IS NOT NULL"]
    values: list[Any] = [tier or ["N", "Z", "T", "L"]]
    if ward:
        conditions.append("ward_code=%s")
        values.append(ward)
    if term := q.strip():
        conditions.append("""(site_id=%s OR registration_code=%s OR
            strpos(unaccent(lower(concat_ws(' ',name,address,label))),unaccent(lower(%s)))>0)""")
        values.extend([term, term.replace("-", ""), term])
    try:
        bounds = parse_bbox(bbox)
    except BadRequest as e:
        raise HTTPException(400, str(e)) from e
    if bounds:
        conditions.append("ST_Intersects(geom,ST_MakeEnvelope(%s,%s,%s,%s,4326))")
        values.extend(bounds)
    sql = f"""SELECT tier||'/'||site_id AS id,site_id,name,address,registration_code,tier,ward_code,geom,clause,
           label,osm_ids,length_m,method,attribution,false AS is_address,false AS verified,
           true AS requires_confirmation,ST_AsGeoJSON(route,7)::jsonb AS route
           FROM ({REFERENCES}) live WHERE """ + " AND ".join(conditions)
    return {**feature_page(sql, values, limit, offset), "note": NOTE}


@router.get("/coverage")
def coverage() -> dict[str, Any]:
    """Citywide counts with all guide options. Count shared sites and coordinates only once."""
    sql = f"""WITH d AS MATERIALIZED ({DIRECTORY}), refs AS MATERIALIZED ({REFERENCES}),
    markers AS MATERIALIZED (
      SELECT site_id,ward_code,point_geom AS geom,'address' AS category,tier FROM d WHERE point_geom IS NOT NULL
      UNION ALL SELECT g.site_id,g.ward_code,g.geom,'guide',g.tier FROM company_guides g JOIN d USING(site_id)
        WHERE d.review='pending' AND NOT d.shadowed AND d.point_geom IS NULL
      UNION ALL SELECT site_id,ward_code,geom,'reference',tier FROM refs WHERE geom IS NOT NULL
    ), counts AS (
      SELECT ward_code, GROUPING(ward_code) AS city_total, count(DISTINCT site_id) AS point_sites,
      -- Count at the same precision as the point features rendered by the client.
      count(DISTINCT ST_AsGeoJSON(geom,9)) AS positions,
      count(DISTINCT site_id) FILTER(WHERE category='address') AS address_sites,
      count(DISTINCT site_id) FILTER(WHERE category='guide') AS guide_sites,
      count(DISTINCT site_id) FILTER(WHERE category='reference') AS reference_sites
      FROM markers GROUP BY GROUPING SETS ((ward_code),())
    ), samples AS (
      SELECT ward_code,count(*) AS sample_sites,jsonb_agg(jsonb_build_object(
          'site_id',site_id,'name',name,'address',address,'clause',clause) ORDER BY site_id) AS samples
      FROM refs WHERE tier='D' GROUP BY ward_code
    ), areas AS (
      SELECT a.geo_code AS ward,a.name,coalesce(c.point_sites,0) AS point_sites,coalesce(c.positions,0) AS positions,
        coalesce(c.address_sites,0) AS address_sites,coalesce(c.guide_sites,0) AS guide_sites,
        coalesce(c.reference_sites,0) AS reference_sites,coalesce(s.sample_sites,0) AS sample_sites,
        coalesce(s.samples,'[]'::jsonb) AS samples,
        CASE WHEN s.sample_sites>0 AND c.point_sites IS NULL
          THEN ST_AsGeoJSON(ST_PointOnSurface(a.geom))::jsonb END AS area_label
      FROM admin_units a LEFT JOIN counts c ON c.ward_code=a.geo_code LEFT JOIN samples s ON s.ward_code=a.geo_code
      WHERE a.parent_code='01' AND a.geography_version='VN-2025' AND a.level='xa_phuong'
    ) SELECT (SELECT to_jsonb(c)-'ward_code'-'city_total' FROM counts c WHERE city_total=1) ||
      jsonb_build_object('wards',count(*),'point_wards',count(*) FILTER(WHERE point_sites>0),
         'sample_sites',coalesce(sum(sample_sites),0),'represented_wards',count(*) FILTER(WHERE point_sites+sample_sites>0)) AS summary,
      coalesce(jsonb_agg(to_jsonb(areas) ORDER BY ward),'[]'::jsonb) AS wards,
      (SELECT jsonb_object_agg(tier,n) FROM (SELECT tier,count(*) AS n FROM markers GROUP BY tier) tiers) AS tiers FROM areas"""
    row = query_one(sql, [])
    assert row is not None
    return {**row, "note": NOTE}
