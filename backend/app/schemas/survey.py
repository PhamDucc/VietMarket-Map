from typing import Literal

from pydantic import BaseModel, Field, field_validator


class PolygonGeometry(BaseModel):
    type: Literal["Polygon"]
    coordinates: list[list[list[float]]] = Field(..., min_length=1)

    @field_validator("coordinates")
    @classmethod
    def ring_has_three_points(cls, v: list[list[list[float]]]) -> list[list[list[float]]]:
        if len(v[0]) < 4:
            raise ValueError("Vòng ngoài cần ít nhất 3 đỉnh (4 tọa độ kể cả điểm đóng vòng)")
        return v


class SurveyCountIn(BaseModel):
    polygon: PolygonGeometry


class SurveyCountOut(BaseModel):
    counts: dict[str, int]
    area_km2: float | None
    population_estimate: float | None
    population_note: str
    wards_touched: int
