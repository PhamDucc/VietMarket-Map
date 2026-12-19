from typing import Any

from fastapi import APIRouter

from app.schemas.scoring import RankIn, RankOut
from app.services import ranking as svc
from app.services.screening import ScreenIn, load_wards, screen

router = APIRouter(prefix="/scoring", tags=["scoring"])


@router.post(
    "/rank",
    response_model=RankOut,
    summary="Điểm cơ hội thử nghiệm theo trọng số, kèm giải thích và độ tin cậy",
)
def rank(body: RankIn) -> dict[str, Any]:
    return svc.rank(body.weights, body.codes)


@router.post("/screen", summary="Sàng lọc xã phường Hà Nội theo năm chỉ số mật độ")
def screen_wards(body: ScreenIn) -> dict[str, Any]:
    return screen(load_wards(body.study), body)
