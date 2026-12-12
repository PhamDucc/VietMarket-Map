from typing import Any

from fastapi import APIRouter

from app.schemas.meta import MetaOut
from app.services import meta as svc

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=MetaOut, summary="Số liệu tổng quát, nguồn dữ liệu, trọng số mặc định")
def meta() -> dict[str, Any]:
    return svc.meta()
