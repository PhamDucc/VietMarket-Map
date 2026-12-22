from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query

from app.services import market_gaps as svc
from app.services.market_area import Category

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/gaps", summary="Phân tích khoảng trống thị trường theo xã, phường Hà Nội")
def get_market_gaps(
    category: Annotated[
        Category,
        Query(description="Nhóm POI từ lớp OSM Hà Nội"),
    ] = "cafe",
    ward: Annotated[
        str | None,
        Query(pattern=r"^[0-9]{5}$", description="Mã xã, phường 5 chữ số (tùy chọn)"),
    ] = None,
) -> dict[str, Any]:
    try:
        return svc.market_gaps(category=category, ward=ward)
    except svc.InvalidParameterError as exc:
        raise HTTPException(422, str(exc)) from exc
    except svc.WardNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
