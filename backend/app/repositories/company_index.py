"""One row per directory entry. Never promote a landmark or a road to an address."""

DIRECTORY = """
WITH matched AS (
 SELECT s.*, coalesce(e.ward_code, s.ward_code) AS evidence_ward, e.tier, e.method,
        e.geom AS evidence_geom, e.attribution AS evidence_source,
        x.geom AS extra_geom, x.method AS extra_method, x.ward_code AS extra_ward,
        x.attribution AS extra_source,
        (s.review='pending' AND v.address_norm IS NOT NULL) AS shadowed
 FROM company_locations s
 LEFT JOIN (SELECT DISTINCT registration_code,address_norm FROM company_locations
            WHERE review='verified' AND address_norm<>'') v USING(registration_code,address_norm)
 LEFT JOIN company_map_evidence e ON s.site_id=e.site_id AND s.review='pending'
 LEFT JOIN company_map_extension x ON s.site_id=x.site_id AND s.review='pending'
), classified AS (
 SELECT *, CASE WHEN review='verified' THEN 'V' WHEN shadowed THEN NULL
  WHEN tier IN ('A','B','C','I') THEN tier
  WHEN extra_geom IS NOT NULL THEN 'E' ELSE tier END AS display_tier
 FROM matched
)
SELECT site_id,name,registration_code,industry,kind,address,address_norm,review,shadowed,
 display_tier AS tier,
 CASE display_tier WHEN 'E' THEN extra_ward WHEN 'V' THEN ward_code ELSE evidence_ward END AS ward_code,
 CASE display_tier WHEN 'V' THEN 'reviewed' WHEN 'E' THEN extra_method ELSE method END AS method,
 CASE display_tier WHEN 'V' THEN attribution WHEN 'E' THEN extra_source ELSE evidence_source END AS source,
 CASE WHEN display_tier='V' THEN geom WHEN display_tier='E' THEN extra_geom
      WHEN display_tier IN ('A','B','C','I') THEN evidence_geom END AS point_geom
FROM classified
"""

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
