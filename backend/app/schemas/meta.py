from datetime import date

from pydantic import BaseModel

from app.schemas.regions import SourceOut


class MetaOut(BaseModel):
    n_areas: int
    n_pois: int
    n_population: int
    poi_from: date | None = None  # ngày chụp dữ liệu điểm, cũ nhất và mới nhất
    poi_to: date | None = None
    has_demo: bool
    has_companies: bool  # danh bạ công ty chỉ có ở bản nội bộ
    sources: list[SourceOut]
    weights: dict[str, float]
    weight_labels: dict[str, str]
    weight_short_labels: dict[str, str]
    unused_weights: list[str]  # chỉ tiêu cả thành phố chưa có số liệu, không tính vào điểm
    max_compare: int
