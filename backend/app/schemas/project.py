"""Vào/ra của API dự án đã lưu."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.services.ranking import MAX_COMPARE
from app.services.studio import Comparison
from pipelines.customer_choices import Segment

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")
]
GeoCode = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,32}$")]
Lng = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Lat = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Weight = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]


# Các mục của bước Xác minh, trùng "id" trong services/site_checks.py
CheckId = Literal["competition", "customers", "residents", "access", "premises", "permits"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Weights(Strict):
    size: Weight
    access: Weight
    demand: Weight
    competition: Weight


class MapPlan(Strict):
    """Trang bản đồ: địa bàn, trọng số, danh sách so sánh, cửa hàng A, điểm đi B và lựa chọn ở tab Vị trí."""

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
