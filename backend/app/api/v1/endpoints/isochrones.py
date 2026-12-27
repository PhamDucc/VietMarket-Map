from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.isochrones import Direction, Mode, isochrones
from app.services.plans import Token, site_tool_use

router = APIRouter(prefix="/market", tags=["market"])


class IsochroneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    lng: float = Field(ge=-180, le=180, strict=True)
    lat: float = Field(ge=-90, le=90, strict=True)
    mode: Mode = "walk"
    direction: Direction = "outbound"
    minutes: list[Literal[5, 10, 15]] = Field(default=[5, 10, 15], min_length=1, max_length=3)

    @field_validator("minutes", mode="before")
    @classmethod
    def valid_minutes(cls, value: Any) -> Any:
        if (
            not isinstance(value, list)
            or not all(type(m) is int for m in value)
            or len(set(value)) != len(value)
        ):
            raise ValueError("Choose distinct whole minutes")
        return value


@router.post("/isochrones")
def get_isochrones(body: IsochroneRequest, token: Token) -> dict[str, Any]:
    with site_tool_use(token):
        if body.direction == "outbound":
            return isochrones(body.lng, body.lat, body.mode, list(body.minutes))
        return isochrones(body.lng, body.lat, body.mode, list(body.minutes), direction=body.direction)
