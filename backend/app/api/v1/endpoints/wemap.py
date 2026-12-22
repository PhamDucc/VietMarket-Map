from typing import Any

from fastapi import APIRouter

from app.services.wemap import gateway

router = APIRouter(prefix="/wemap", tags=["wemap"])


@router.get("/status")
def status() -> dict[str, Any]:
    """Local budget only. Does not contact WeMap."""
    return gateway().status()
