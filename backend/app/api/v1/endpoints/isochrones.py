from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.isochrones import Direction, Mode, isochrones
from app.services.plans import Token, site_tool_use
from app.services.supply import LABEL, Source, within

router = APIRouter(prefix="/market", tags=["market"])


class IsochroneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    lng: float = Field(ge=-180, le=180, strict=True)
    lat: float = Field(ge=-90, le=90, strict=True)
    supply: Source = "osm"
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
            result = isochrones(body.lng, body.lat, body.mode, list(body.minutes))
        else:
            result = isochrones(body.lng, body.lat, body.mode, list(body.minutes), direction=body.direction)
        if body.supply != "osm":
            for band in result["bands"]:
                group = within(band["geometry"], body.supply, "cafe")
                if band["counts"] is not None:
                    band["counts"]["cafe"] = group["cafes"]
            result["supply_label"] = LABEL[body.supply]
        return result
