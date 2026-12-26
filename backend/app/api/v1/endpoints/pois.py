from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.services import pois as svc

router = APIRouter(prefix="/pois", tags=["pois"])


@router.get("", summary="Điểm quan tâm trong khung nhìn (GeoJSON)")
def list_pois(
    bbox: str | None = Query(None, description="west,south,east,north"),
    category: str | None = Query(
        None, description="cafe,education,office,transit,retail,health,finance,food,market"
    ),
    offset: int = Query(0, ge=0),
    ward: str | None = None,
    hanoi_only: bool = False,
    q: str | None = None,
    limit: int = Query(8000, ge=1, le=20000),
) -> dict[str, Any]:
    try:
        return svc.feature_collection(bbox, category, limit, offset, ward, q, hanoi_only=hanoi_only)
    except svc.BadRequest as e:
        raise HTTPException(400, str(e)) from e
