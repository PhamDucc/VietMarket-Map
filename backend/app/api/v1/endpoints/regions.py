from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.db.session import query
from app.schemas.regions import ProfileOut
from app.services import regions as svc

router = APIRouter(prefix="/regions", tags=["regions"])


@router.get("", summary="Danh sách địa bàn và ranh giới (GeoJSON)")
def list_regions(
    level: str | None = Query(None, description="cấp hành chính, ví dụ xa_phuong"),
    parent: str | None = Query(None, description="mã địa bàn cấp cha"),
) -> dict[str, Any]:
    return svc.feature_collection(level, parent)


@router.get("/{geo_code}/profile", response_model=ProfileOut, summary="Hồ sơ một địa bàn")
def region_profile(geo_code: str) -> dict[str, Any]:
    r = svc.profile(geo_code)
    if not r:
        raise HTTPException(404, "Không tìm thấy địa bàn")
    return r


@router.get("/coverage", summary="Kiểm tra độ phủ của các lớp theo xã, phường")
def coverage() -> dict[str, Any]:
    rows = query("""
       SELECT a.geo_code,a.name,o.area_km2,o.population,o.pop_source,o.pop_period,o.pop_status,
         o.n_poi,o.n_verified AS verified_pois,
         (SELECT count(*) FROM road_segments t WHERE ST_Intersects(a.geom,t.geom)) AS roads_touching,
         (SELECT count(*) FROM company_locations c WHERE c.ward_code=a.geo_code AND c.review='verified'
           AND ST_Contains(a.geom,c.geom)) AS verified_sites
       FROM admin_units a JOIN area_overview o USING(geo_code)
       WHERE a.level='xa_phuong' AND a.parent_code='01' AND a.geography_version='VN-2025'
       ORDER BY a.geo_code""")
    return {
        "wards": len(rows),
        "with_population": sum(r["population"] is not None for r in rows),
        "with_pois": sum(r["n_poi"] > 0 for r in rows),
        "with_roads": sum(r["roads_touching"] > 0 for r in rows),
        "with_verified_sites": sum(r["verified_sites"] > 0 for r in rows),
        "note": "Số 0 có thể do lớp chưa được thu thập. Một đường có thể giao nhiều xã, phường.",
        "results": rows,
    }
