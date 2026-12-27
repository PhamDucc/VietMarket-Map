from typing import Any

from fastapi import APIRouter

from app.services.plans import Token, site_tool_use
from app.services.recommendations import Recommend, recommend

router = APIRouter(prefix="/market", tags=["market"])


@router.post("/recommendations")
def get_recommendations(body: Recommend, token: Token) -> dict[str, Any]:
    with site_tool_use(token):
        return recommend(body)
