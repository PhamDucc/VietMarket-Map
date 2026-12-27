from pydantic import BaseModel

from app.schemas.regions import SourceOut


class MetaOut(BaseModel):
    n_areas: int
    n_pois: int
    n_population: int
    has_demo: bool
    sources: list[SourceOut]
    weights: dict[str, float]
    weight_labels: dict[str, str]
    weight_short_labels: dict[str, str]
    unused_weights: list[str]  # chỉ tiêu cả thành phố chưa có số liệu, không tính vào điểm
    max_compare: int
