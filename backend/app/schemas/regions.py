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
    area_km2: float | None = None
    lng: float
    lat: float
    # None: chưa thu thập điểm ở địa bàn này
    n_cafe: int | None
    n_education: int | None
    n_office: int | None
    n_transit: int | None
    n_poi: int | None
    n_verified: int
    population: float | None = None
    pop_status: str | None = None
    pop_period: str | None = None
    pop_source: str | None = None
    demand_index: float | None = None
    population_density: float | None = None
    cafe_density: float | None = None
    anchor_density: float | None = None


class ParentOut(BaseModel):
    geo_code: str
    name: str
    level: str


class ChildrenOut(BaseModel):
    level: str
    total: int


class ProfileOut(AreaOverview):
    parents: list[ParentOut]  # từ cao xuống thấp
    children: ChildrenOut | None
    notes: list[str]
    sources: list[SourceOut]


class PlaceResult(BaseModel):
    site_id: str | None = None
    tier: str | None = None
    method: str | None = None
    source: str | None = None
    address: str | None = None
    verified: bool = False
    kind: str
    id: str
    geo_code: str | None
    name: str
    lng: float | None
    lat: float | None


class PlaceSearchOut(BaseModel):
    query: str
    results: list[PlaceResult]
    message: str | None = None
