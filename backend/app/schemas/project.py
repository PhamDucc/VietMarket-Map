"""Vào/ra của API dự án đã lưu."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from shapely.geometry import Polygon

from app.services.ranking import MAX_COMPARE
from app.services.studio import Comparison
from pipelines.customer_choices import Segment

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")
]
QueryText = Annotated[str, StringConstraints(max_length=100, pattern=r"^[^\x00-\x1f]*$")]
GeoCode = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,32}$")]
Lng = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Lat = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Zoom = Annotated[float, Field(ge=0, le=22, allow_inf_nan=False)]
Score = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Weight = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]

MAX_POLYGON_POINTS = 200

# Các mục của bước Xác minh, trùng "id" trong services/site_checks.py
CheckId = Literal["competition", "customers", "residents", "access", "premises", "permits"]
CompanyLayer = Literal["VAB", "CIE", "F", "G", "Q", "restored", "NZL", "T", "area"]
CompanyMode = Literal["", "V", "VA"]
MarketSource = Literal["osm", "merged", "strict"]
MarketLayer = Literal[
    "business",
    "food",
    "retail",
    "residential",
    "offices",
    "education",
    "health",
    "access",
    "rent",
    "sale",
    "economy",
    "address",
    "coverage",
    "additional",
    "proximity",
    "consensus",
    "refinement",
    "approved",
    "numbered",
    "improved",
    "outlets",
    "outlet_food",
    "outlet_retail",
    "outlet_business",
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Weights(Strict):
    size: Weight
    access: Weight
    demand: Weight
    competition: Weight


class Viewport(Strict):
    """Khung nhìn bản đồ: tâm, mức phóng và khung bao WGS84 tùy chọn."""

    center: tuple[Lng, Lat]
    zoom: Zoom
    bounds: tuple[Lng, Lat, Lng, Lat] | None = None

    @field_validator("bounds")
    @classmethod
    def valid_bounds(
        cls, v: tuple[float, float, float, float] | None
    ) -> tuple[float, float, float, float] | None:
        if v is not None and not (v[0] < v[2] and v[1] < v[3]):
            raise ValueError("Khung nhìn bounds phải có west < east và south < north")
        return v


class DrawnPolygon(Strict):
    """Vùng khảo sát tự vẽ (GeoJSON Polygon 1 vòng khép kín, tối đa 200 đỉnh)."""

    type: Literal["Polygon"]
    coordinates: list[list[tuple[Lng, Lat]]] = Field(min_length=1, max_length=1)

    @field_validator("coordinates")
    @classmethod
    def valid_ring(cls, v: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
        ring = v[0]
        if len(ring) < 4 or len(ring) > MAX_POLYGON_POINTS + 1 or ring[0] != ring[-1]:
            raise ValueError(f"Vòng đa giác phải khép kín và có từ 3 đến {MAX_POLYGON_POINTS} đỉnh")
        polygon = Polygon(ring)
        if not polygon.is_valid or polygon.area <= 0:
            raise ValueError("Đa giác tự vẽ không hợp lệ hoặc tự cắt")
        return v


class CompanyLayers(Strict):
    """Trạng thái bảng lớp doanh nghiệp trên bản đồ."""

    layers: list[CompanyLayer] = Field(default_factory=list, max_length=9)
    mode: CompanyMode = ""
    ward: GeoCode | Literal[""] = ""
    q: QueryText = ""

    @field_validator("layers")
    @classmethod
    def unique_layers(cls, v: list[CompanyLayer]) -> list[CompanyLayer]:
        if len(set(v)) != len(v):
            raise ValueError("Danh sách lớp doanh nghiệp không được trùng lặp")
        return v


class MarketFilters(Strict):
    """Trạng thái khối Thị trường mở rộng (#market-enabled và #market-filters)."""

    enabled: bool = False
    layer: MarketLayer = "business"
    ward: GeoCode | Literal[""] = ""
    q: QueryText = ""
    batch: Literal[0, 1, 2] = 0
    min_score: Score = 0.0
    heat: bool = False
    source: Literal["", "osm", "overture", "wemap", "other"] = ""
    year: str = Field("", pattern=r"^([0-9]{4}|none)?$")


class MapPlan(Strict):
    """Trang bản đồ: địa bàn, trọng số, danh sách so sánh, cửa hàng A, điểm đi B và trạng thái bản đồ."""

    kind: Literal["map"]
    ward: GeoCode | None = None
    ward_name: str = Field(default="", max_length=120)
    group: Segment = "office"  # nhóm khách ở tab Chọn
    budget: int = Field(default=35000, ge=15000, le=100000)  # ngân sách một ly, đồng
    weights: Weights
    pins: list[GeoCode] = Field(default_factory=list, max_length=MAX_COMPARE)
    category: Literal["cafe", "food", "retail", "finance", "health"] = "cafe"
    radius_m: Literal[200, 400, 800] = 400
    a: tuple[Lng, Lat] | None = None
    b: tuple[Lng, Lat] | None = None
    zone_mode: Literal["walk", "motorbike"] = "walk"
    zone_direction: Literal["inbound", "outbound"] = "inbound"
    route_mode: Literal["car", "walk", "motorbike"] = "walk"
    checks: dict[CheckId, Literal["ok", "issue"]] = Field(default_factory=dict)  # mục đã kiểm tra tại điểm A
    viewport: Viewport | None = Field(None, exclude_if=lambda v: v is None)
    polygon: DrawnPolygon | None = Field(None, exclude_if=lambda v: v is None)
    companies: CompanyLayers | None = Field(None, exclude_if=lambda v: v is None)
    market: MarketFilters | None = Field(None, exclude_if=lambda v: v is None)
    research_layer: Literal["", "cafe", "alleys"] = Field("", exclude_if=lambda v: not v)
    market_source: MarketSource = Field("osm", exclude_if=lambda v: v == "osm")


class SitesPlan(Strict):
    kind: Literal["sites"]
    comparison: Comparison


class GridPlan(Strict):
    """Ô đã chọn và điều kiện lọc trên lưới phường Cầu Giấy."""

    kind: Literal["grid"]
    cell: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_.:-]+$")
    school: Literal[0, 200, 400, 800] = 0
    max_other: int | None = Field(default=None, ge=0, le=100)


Content = Annotated[MapPlan | SitesPlan | GridPlan, Field(discriminator="kind")]


class ProjectIn(Strict):
    name: Name
    content: Content


class ProjectPatch(Strict):
    name: Name | None = None
    content: Content | None = None


class ProjectOut(BaseModel):
    id: UUID
    name: str
    content: Content
    created_at: datetime
    updated_at: datetime


class ProjectList(BaseModel):
    limit: int | None  # None = không giới hạn
    items: list[ProjectOut]
