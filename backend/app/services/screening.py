"""Compare like-for-like ward densities using one reviewed study and one population vintage."""

import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.db.session import query
from app.services.scoring import normalize

WEIGHTS = {"residents": 30.0, "business": 20.0, "access": 20.0, "anchors": 15.0, "competition": 15.0}


class ScreenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    study: str | None = Field(default=None, min_length=1, max_length=80)
    codes: list[str] | None = Field(default=None, max_length=126)
    weights: dict[str, float] = Field(default_factory=dict)

    @field_validator("weights", mode="before")
    @classmethod
    def check_weights(cls, v: Any) -> Any:
        if (
            not isinstance(v, dict)
            or set(v) - set(WEIGHTS)
            or any(type(x) not in (int, float) or x < 0 or x > 1e100 for x in v.values())
        ):
            raise ValueError("Unknown indicator or invalid non-negative weight")
        total = sum({**WEIGHTS, **v}.values())
        if not math.isfinite(total) or total <= 0:
            raise ValueError("Expected a positive finite total")
        return v


def load_wards(study: str | None) -> list[dict[str, Any]]:
    return query(
        """
    SELECT a.geo_code,a.name,ST_Area(a.geom::geography)/1e6 AS area_km2,
        p.value::float8 AS residents,
        coalesce((SELECT jsonb_object_agg(metric,jsonb_build_object(
          'value',measured,'source',source,'collected_on',collected_on))
          FROM market_measurements m WHERE m.geo_code=a.geo_code AND m.study=%s),'{}'::jsonb) AS measures
    FROM admin_units a LEFT JOIN indicator_values p ON p.geo_code=a.geo_code AND p.indicator_id='population'
        AND p.period='2025' AND p.source_id='hn_plan' AND p.geography_version=a.geography_version
    WHERE a.parent_code='01' AND a.level='xa_phuong' AND a.geography_version='VN-2025'
    ORDER BY a.geo_code""",
        (study,),
    )


def screen(rows: list[dict[str, Any]], body: ScreenIn) -> dict[str, Any]:
    weights = {**WEIGHTS, **body.weights}
    active = [k for k, w in weights.items() if w > 0]
    results = []
    for row in rows:
        area = row["area_km2"]
        raw = {"residents": row["residents"], **{k: v["value"] for k, v in row["measures"].items()}}
        densities = {k: raw[k] / area if area > 0 and raw.get(k) is not None else None for k in WEIGHTS}
        missing = [k for k in active if densities[k] is None]
        results.append(
            {
                **row,
                "density": densities,
                "missing": missing,
                "eligible": not missing,
                "rank": None,
                "score": None,
                "contributions": {},
                "recommendation": "Cần bổ sung dữ liệu",
            }
        )
    eligible = [r for r in results if r["eligible"]]
    normal = {k: normalize({r["geo_code"]: r["density"][k] for r in eligible}) for k in active}
    for r in eligible:
        parts = {}
        for k in active:
            val = normal[k][r["geo_code"]]
            assert val is not None
            parts[k] = (1 - val if k == "competition" else val) * 100 * weights[k] / sum(weights.values())
        r["contributions"] = parts
        r["score"] = round(sum(parts.values()), 4)
        r["recommendation"] = (
            "Cần thêm địa bàn đối chiếu"
            if len(eligible) < 2
            else "Ưu tiên đối chiếu nguồn bổ sung"
            if r["score"] >= 60
            else "Ưu tiên thấp"
        )
    results.sort(key=lambda r: (not r["eligible"], -(r["score"] or 0), r["geo_code"]))
    for i, r in enumerate(results[: len(eligible)]):
        r["rank"] = results[i - 1]["rank"] if i and results[i - 1]["score"] == r["score"] else i + 1
    return {
        "study": body.study,
        "weights": weights,
        "active": active,
        "total": len(rows),
        "eligible_count": len(eligible),
        "population_source": "hn_plan",
        "period": "2025",
        "geography_version": "VN-2025",
        "note": "Chỉ số gián tiếp trên mỗi km², dùng sàng lọc địa bàn. Cần đối chiếu lưu lượng, giá thuê và nhu cầu thực tế.",
        "results": [r for r in results if body.codes is None or r["geo_code"] in body.codes],
    }
