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
    recommendation: str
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


class RankOut(BaseModel):
    weights: dict[str, float]
    labels: dict[str, str]
    short_labels: dict[str, str]
    max_compare: int
    disclaimer: str
    results: list[RankRow]
    stability: Stability
