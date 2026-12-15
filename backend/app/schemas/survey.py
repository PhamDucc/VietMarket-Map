from typing import Literal

from pydantic import BaseModel, Field, PositiveInt, field_validator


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


class LocalNeeds(BaseModel):
    purchase_reasons: None = None
    reason: str


class LocalPreferences(BaseModel):
    preferred_drinks: None = None
    maximum_acceptable_price_vnd: None = None
    reason: str


class LocalBehavior(BaseModel):
    purchases_per_week: None = None
    spending_per_visit_vnd: None = None
    walking_distance_m: None = None
    reason: str


class ReferenceInsight(BaseModel):
    source_id: str
    source_name: str
    source_version: str
    indicator_id: str
    indicator_name: str
    segment: str
    period: str
    geography_scope: str
    population_scope: str
    study_sample_size: PositiveInt | None
    denominator: PositiveInt | None
    value: float | None
    unit: str
    method: str
    source_page: str
    source_url: str
    limitations: str
    missing_reason: str | None
    observation_status: Literal["secondary_report"] = "secondary_report"
    is_local_estimate: Literal[False] = False


class SurveySummaryOut(BaseModel):
    geo_code: str
    name: str
    level: Literal["xa_phuong", "grid"]
    parent_code: str | None
    grid_version: str | None
    sample_size: Literal[0] = 0
    insufficient_sample: Literal[True] = True
    survey_status: Literal["not_collected"] = "not_collected"
    d_raw: None = None
    needs: LocalNeeds
    preferences: LocalPreferences
    behavior: LocalBehavior
    reference_insights: list[ReferenceInsight]
    reference_note: str
