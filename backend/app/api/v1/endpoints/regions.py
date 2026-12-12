from typing import Any

from fastapi import APIRouter, HTTPException, Query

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
