from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.services.scoring import resolve_weights


class RankIn(BaseModel):
    weights: dict[str, float] = Field(default_factory=dict)
    codes: list[str] | None = None

    @field_validator("weights")
    @classmethod
    def validate_weights(cls, v: dict[str, float]) -> dict[str, float]:
        resolve_weights(v)
        return v


class RankRow(BaseModel):
    geo_code: str
    name: str
    eligible: bool = True
    score: float
    rank: int
    rank_default: int
    rank_change: int
    confidence: float
    confidence_label: str
    status: Literal["ahead", "below", "unknown"]
    recommendation: str
    reason: str
    contributions: dict[str, float]
    base: float
    missing: list[str]
    flags: list[str]
    raw: dict[str, float | None]


class Scenario(BaseModel):
    id: str
    indicator: str | None
    delta_pct: int
    weights: dict[str, float]


class StabilityRow(BaseModel):
    geo_code: str
    name: str
    rank: int
    best: int
    worst: int
    top_hits: int


class Stability(BaseModel):
    eligible: int
    scenarios: list[Scenario]
    top_k: int
    stable_count: int
    rows: list[StabilityRow]


class Summary(BaseModel):
    threshold: float
    ahead: int
    below: int
    unknown: int


class RankOut(BaseModel):
    weights: dict[str, float]
    shares: dict[
        str, float
    ]  # phần trăm đang thật sự dùng; thiếu "demand" nghĩa là chỉ tiêu này không được tính
    summary: Summary
    labels: dict[str, str]
    short_labels: dict[str, str]
    max_compare: int
    disclaimer: str
    results: list[RankRow]
    stability: Stability
