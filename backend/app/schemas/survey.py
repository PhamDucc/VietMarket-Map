from typing import Literal

from pydantic import BaseModel, Field, field_validator
from shapely.geometry import Polygon


class PolygonGeometry(BaseModel):
    type: Literal["Polygon"]
    coordinates: list[list[list[float]]] = Field(..., min_length=1)

    @field_validator("coordinates")
    @classmethod
    def ring_has_three_points(cls, v: list[list[list[float]]]) -> list[list[list[float]]]:
        if sum(map(len, v)) > 10000:
            raise ValueError("Tối đa 10.000 điểm")
        for ring in v:
            if len(ring) < 4 or ring[0] != ring[-1]:
                raise ValueError("Vòng phải khép kín và có ít nhất ba đỉnh")
            if any(len(p) != 2 or not (-180 <= p[0] <= 180 and -90 <= p[1] <= 90) for p in ring):
                raise ValueError("Tọa độ phải là cặp kinh độ và vĩ độ hợp lệ")
        polygon = Polygon(v[0], v[1:])
        if not polygon.is_valid or polygon.area <= 0:
            raise ValueError("Đa giác không hợp lệ hoặc tự cắt")
        return v


class SurveyCountIn(BaseModel):
    polygon: PolygonGeometry


class SurveyCountOut(BaseModel):
    counts: dict[str, int]
    company_sites_by_tier: dict[str, int]
    area_km2: float | None
    population_estimate: float | None
    population_note: str
    wards_touched: int
