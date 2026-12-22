"""Reconcile directory, address points, and context-only evidence for a coverage dashboard."""

from typing import Any

from fastapi import APIRouter

from app.db.session import query
from app.repositories.company_index import DIRECTORY
from app.services.market_area import WARD_SQL

router = APIRouter(tags=["quality"])


@router.get("/data/quality")
def quality() -> dict[str, Any]:
    rows = query(f"""WITH d AS ({DIRECTORY}), wards AS ({WARD_SQL}), buckets AS (
      SELECT w.geo_code, d.site_id, d.point_geom, d.industry,
        CASE WHEN d.shadowed THEN 'shadowed' WHEN d.review='rejected' THEN 'rejected'
             WHEN tier='V' THEN 'verified'
             WHEN tier='A' THEN 'strong_match'
             WHEN tier IN ('B','C') THEN 'reference'
             WHEN tier IN ('I','E') THEN 'estimated'
             WHEN tier='R' THEN 'road'
             WHEN tier IN ('N','Z') THEN 'landmark'
             WHEN coalesce(d.address_norm,'')='' THEN 'missing_address'
             ELSE 'unresolved' END AS state
      FROM d LEFT JOIN wards w ON d.ward_code=w.geo_code
    ), totals AS (
      SELECT geo_code, grouping(geo_code) AS overall, count(*) AS sites,
        count(point_geom) AS address_sites, count(DISTINCT ST_AsBinary(point_geom)) AS positions,
        count(*) FILTER (WHERE coalesce(trim(industry),'')='') AS missing_industry,
        count(*) FILTER (WHERE state NOT IN ('shadowed','rejected')) AS active_sites,
        count(*) FILTER (WHERE state NOT IN ('shadowed','rejected') AND coalesce(trim(industry),'')='') AS active_missing_industry,
        count(*) FILTER (WHERE state='verified') AS verified,
        count(*) FILTER (WHERE state='shadowed') AS shadowed,
        count(*) FILTER (WHERE state='rejected') AS rejected,
        count(*) FILTER (WHERE state='strong_match') AS strong_match,
        count(*) FILTER (WHERE state='reference') AS reference,
        count(*) FILTER (WHERE state='estimated') AS estimated,
        count(*) FILTER (WHERE state='road') AS road,
        count(*) FILTER (WHERE state='landmark') AS landmark,
        count(*) FILTER (WHERE state='missing_address') AS missing_address,
        count(*) FILTER (WHERE state='unresolved') AS unresolved
      FROM buckets GROUP BY GROUPING SETS ((geo_code),())
    )
    SELECT w.geo_code AS ward,w.name,w.population,t.* FROM wards w FULL JOIN totals t USING(geo_code)
    ORDER BY w.geo_code""")
    summary = next(r for r in rows if r["overall"])
    empty = dict.fromkeys(summary, 0)

    def counts(row: dict[str, Any]) -> dict[str, Any]:
        result = {
            k: row[k] or 0 for k in empty if k not in ("ward", "geo_code", "name", "population", "overall")
        }
        return result

    wards = [
        dict(counts(r), ward=r["ward"], name=r["name"], population=r["population"]) for r in rows if r["ward"]
    ]
    unknown = next((counts(r) for r in rows if not r["ward"] and not r["overall"]), counts(empty))
    return {
        "summary": counts(summary),
        "wards": wards,
        "unassigned": unknown,
        "wards_with_points": sum(bool(r["address_sites"]) for r in wards),
        "by_unit_type": {
            kind: {
                "areas": len(group),
                "areas_with_points": sum(bool(r["address_sites"]) for r in group),
                "address_sites": sum(r["address_sites"] for r in group),
                "without_points": [r["ward"] for r in group if not r["address_sites"]],
            }
            for kind, prefix in [("commune", "xã "), ("ward", "phường ")]
            for group in [[w for w in wards if w["name"].casefold().startswith(prefix)]]
        },
        "basis": "V+A+B+C+I+E",
        "source": "Danh bạ Hà Nội, HHTIP, OSM, hn_plan 2025",
        "note": "Đếm theo hồ sơ. Thiếu điểm không có nghĩa là địa bàn không có doanh nghiệp.",
    }
