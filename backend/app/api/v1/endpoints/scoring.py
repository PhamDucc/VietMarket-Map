from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from app.schemas.scoring import RankIn, RankOut
from app.services import ranking as svc
from app.services.screening import ScreenIn, load_wards, screen
from app.services.secondary import secondary
from app.services.secondary_export import to_csv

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


@router.get("/secondary", summary="So sánh xã phường bằng dữ liệu thứ cấp và độ nhạy")
def secondary_wards(codes: Annotated[list[str] | None, Query(max_length=126)] = None) -> dict[str, Any]:
    return secondary(codes)


@router.get(
    "/secondary.csv",
    summary="Tải bảng xếp hạng chỉ báo thứ cấp",
    response_class=Response,
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}},
)
def secondary_csv(codes: Annotated[list[str] | None, Query(max_length=126)] = None) -> Response:
    return Response(
        content=to_csv(secondary(codes), codes),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="hanoi-secondary.csv"'},
    )
