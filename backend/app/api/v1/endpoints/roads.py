from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.repositories.layers import layer
from app.services.pois import BadRequest, parse_bbox

router = APIRouter(prefix="/roads", tags=["roads"])


@router.get("")
def roads(
    bbox: str | None = None,
    ward: str | None = None,
    q: str | None = None,
    highway: str | None = None,
    alley: bool = False,
    hanoi_only: bool = False,
    limit: int = Query(1000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    try:
        return layer(
            "roads",
            parse_bbox(bbox),
            ward,
            q,
            highway.split(",") if highway else None,
            limit,
            offset,
            alley=alley,
            hanoi_only=hanoi_only,
        )
    except BadRequest as exc:
        raise HTTPException(400, str(exc)) from exc
