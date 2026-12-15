from datetime import date
from typing import Literal

from pydantic import BaseModel


class SourceOut(BaseModel):
    source_id: str
    name: str
    license: str | None = None
    geo_level: str | None = None
    url: str | None = None
    note: str | None = None


class AreaOverview(BaseModel):
    geo_code: str
    name: str
    level: str
    geography_version: str | None = None
    parent_code: str | None = None
    valid_from: date | None = None
    area_km2: float | None = None
    lng: float
    lat: float
    n_cafe: int
    n_education: int
    n_office: int
    n_transit: int
    n_poi: int
    n_verified: int
    poi_coverage_status: Literal["complete", "partial", "unknown"] = "unknown"
    population: float | None = None
    pop_status: str | None = None
    pop_period: str | None = None
    pop_source: str | None = None
    pop_unit: str | None = None
    pop_level: str | None = None
    pop_quality_flag: str | None = None
    pop_geography_version: str | None = None
    demand_index: float | None = None
    cafe_density: float | None = None
    anchor_density: float | None = None


class ProfileOut(AreaOverview):
    notes: list[str]
    sources: list[SourceOut]


class PlaceResult(BaseModel):
    geo_code: str
    name: str
    lng: float
    lat: float


class PlaceSearchOut(BaseModel):
    query: str
    results: list[PlaceResult]
    message: str | None = None
