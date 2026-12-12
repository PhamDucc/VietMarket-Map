from typing import Any

from fastapi import APIRouter

from app.schemas.scoring import RankIn, RankOut
from app.services import ranking as svc

router = APIRouter(prefix="/scoring", tags=["scoring"])


@router.post(
    "/rank",
    response_model=RankOut,
    summary="Điểm cơ hội thử nghiệm theo trọng số, kèm giải thích và độ tin cậy",
)
def rank(body: RankIn) -> dict[str, Any]:
    return svc.rank(body.weights, body.codes)
