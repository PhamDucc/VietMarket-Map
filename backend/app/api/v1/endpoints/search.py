from typing import Any

from fastapi import APIRouter, Query

from app.schemas.regions import PlaceSearchOut
from app.services import regions as svc

router = APIRouter(prefix="/search", tags=["search"])


@router.get(
    "/places",
    response_model=PlaceSearchOut,
    summary="Tìm địa bàn theo tên (gõ có hoặc không dấu) hoặc mã địa bàn",
)
def search_places(q: str = Query(..., min_length=1), limit: int = Query(8, ge=1, le=50)) -> dict[str, Any]:
    return svc.search_places(q, limit)
