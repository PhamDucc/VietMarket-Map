from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.schemas.survey import SurveyCountIn, SurveyCountOut, SurveySummaryOut
from app.services import survey as svc

router = APIRouter(prefix="/survey", tags=["survey"])


@router.get(
    "/summary",
    response_model=SurveySummaryOut,
    summary="Khảo sát địa phương chưa thu thập và thông tin khách hàng tham khảo",
)
def survey_summary(
    geo_code: str = Query(..., min_length=1, max_length=250, description="Mã phường hoặc cell_id"),
) -> dict[str, Any]:
    result = svc.summary(geo_code)
    if result is None:
        raise HTTPException(404, "Không tìm thấy phường hoặc ô lưới")
    return result


@router.post(
    "/count", response_model=SurveyCountOut, summary="Đếm điểm và dân số ước tính trong vùng khảo sát vẽ tay"
)
def survey_count(body: SurveyCountIn) -> dict[str, Any]:
    return svc.count_in_polygon(body.polygon.model_dump())
