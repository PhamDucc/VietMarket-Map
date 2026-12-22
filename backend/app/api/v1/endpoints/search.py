from typing import Any, Literal

from fastapi import APIRouter, Query

from app.schemas.regions import PlaceSearchOut
from app.services import regions as svc

router = APIRouter(prefix="/search", tags=["search"])


@router.get(
    "/places",
    response_model=PlaceSearchOut,
    summary="Tìm địa bàn, đường, POI và cơ sở theo tên hoặc mã",
)
def search_places(
    q: str = Query(..., min_length=1, max_length=250),
    limit: int = Query(8, ge=1, le=50),
    kind: Literal["region", "road", "poi", "company", "all"] = "region",
    extended: bool = False,
) -> dict[str, Any]:
    return svc.search_places(q, limit, kind, extended)
