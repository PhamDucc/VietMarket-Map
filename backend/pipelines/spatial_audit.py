"""Read-only reconciliation of the loaded Hanoi map. Keep outliers for inspection."""

import json
from typing import Any

from app.db.session import query, query_one
from app.repositories.company_index import DIRECTORY
from app.services.market_area import WARD_SQL


def spatial_audit() -> dict[str, Any]:
    pois = query(f"""WITH w AS ({WARD_SQL})
        SELECT p.osm_id,count(w.geo_code) FILTER(WHERE ST_Contains(w.geom,p.geom)) AS matches,
        count(w.geo_code) AS covered FROM pois p
        LEFT JOIN w ON ST_Covers(w.geom,p.geom)
        WHERE p.source_id='osm_pois'
        GROUP BY p.id,p.osm_id HAVING count(w.geo_code) FILTER(WHERE ST_Contains(w.geom,p.geom))<>1 ORDER BY p.osm_id""")
    roads = query(f"""WITH w AS ({WARD_SQL}), touched AS (
        SELECT DISTINCT r.osm_id FROM w JOIN road_segments r ON ST_Intersects(w.geom,r.geom)
        WHERE r.source_id='osm_roads')
        SELECT osm_id FROM road_segments r WHERE source_id='osm_roads'
        AND NOT EXISTS (SELECT FROM touched t WHERE t.osm_id=r.osm_id) ORDER BY osm_id""")
    sites = query(f"""WITH d AS ({DIRECTORY}), w AS ({WARD_SQL})
        SELECT d.site_id,d.ward_code AS declared_ward,count(w.geo_code) AS matches,
        array_agg(w.geo_code ORDER BY w.geo_code) FILTER (WHERE w.geo_code IS NOT NULL) AS matched_wards FROM d
        LEFT JOIN w ON ST_Contains(w.geom,d.point_geom)
        WHERE d.point_geom IS NOT NULL AND NOT d.shadowed AND d.review <> 'rejected'
        GROUP BY d.site_id,d.ward_code
        HAVING count(w.geo_code)<>1 OR min(w.geo_code) IS DISTINCT FROM d.ward_code ORDER BY d.site_id""")
    counts = query_one(f"""WITH w AS ({WARD_SQL}),d AS ({DIRECTORY})
        SELECT (SELECT count(*) FROM w) wards,
        (SELECT count(*) FROM w WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom)) invalid_shapes,
        (SELECT count(*) FROM w WHERE population IS NULL OR population<=0) missing_population,
        (SELECT count(*) FROM pois WHERE source_id='osm_pois') pois,
        (SELECT count(*) FROM road_segments WHERE source_id='osm_roads') roads,
        (SELECT count(point_geom) FROM d WHERE NOT shadowed AND review <> 'rejected') address_sites""")
    return {
        "loaded": counts,
        "poi_unassigned": sum(r["matches"] == 0 for r in pois),
        "poi_on_boundary_only": sum(r["matches"] == 0 and r["covered"] > 0 for r in pois),
        "poi_ambiguous": sum(r["matches"] > 1 for r in pois),
        "roads_outside": len(roads),
        "address_conflicts": len(sites),
        "review": {"pois": pois, "roads": [r["osm_id"] for r in roads], "companies": sites},
    }


if __name__ == "__main__":
    print(json.dumps(spatial_audit(), ensure_ascii=False))
