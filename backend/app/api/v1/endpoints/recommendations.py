from typing import Any

from fastapi import APIRouter

from app.services.recommendations import Recommend, recommend

router = APIRouter(prefix="/market", tags=["market"])


@router.post("/recommendations")
def get_recommendations(body: Recommend) -> dict[str, Any]:
    return recommend(body)
