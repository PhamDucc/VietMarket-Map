from pydantic import BaseModel, Field


class RankIn(BaseModel):
    weights: dict[str, float] = Field(default_factory=dict)
    codes: list[str] | None = None


class RankRow(BaseModel):
    geo_code: str
    name: str
    score: float
    rank: int
    rank_default: int
    rank_change: int
    confidence: float
    confidence_label: str
    recommendation: str
    contributions: dict[str, float]
    base: float
    missing: list[str]
    flags: list[str]
    raw: dict[str, float | None]


class RankOut(BaseModel):
    weights: dict[str, float]
    labels: dict[str, str]
    short_labels: dict[str, str]
    max_compare: int
    disclaimer: str
    results: list[RankRow]
