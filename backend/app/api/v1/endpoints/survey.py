from typing import Any

from fastapi import APIRouter

from app.schemas.survey import SurveyCountIn, SurveyCountOut
from app.services import survey as svc

router = APIRouter(prefix="/survey", tags=["survey"])


@router.post(
    "/count", response_model=SurveyCountOut, summary="Đếm điểm và dân số ước tính trong vùng khảo sát vẽ tay"
)
def survey_count(body: SurveyCountIn) -> dict[str, Any]:
    return svc.count_in_polygon(body.polygon.model_dump())
