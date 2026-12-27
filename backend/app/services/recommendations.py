"""Sample public streets in a ward. Return screening points, never premises or sales forecasts."""

import math
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.db.session import query, query_one
from app.services.market_area import CATEGORIES, WARD_SQL, metrics
from app.services.supply import LABEL, Source, apply_catchments

DEFAULTS = {"population": 40.0, "anchors": 25.0, "access": 15.0, "competition": 20.0}
ANCHORS = {"education", "office", "market", "health", "retail", "transit"}


class Recommend(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    ward: str = Field(pattern=r"^[0-9]{5}$")
    category: str = "cafe"
    supply: Source = "osm"
    radius_m: int = Field(default=400, ge=200, le=1000, strict=True)
    limit: int = Field(default=5, ge=1, le=15, strict=True)
    spacing_m: int = Field(default=300, ge=100, le=2000, strict=True)
    evidence_only: bool = False
    weights: dict[str, float] = Field(default_factory=dict)

    @field_validator("category")
    @classmethod
    def category_known(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError("Unknown POI category")
        return v

    @field_validator("weights", mode="before")
    @classmethod
    def valid_weights(cls, v: Any) -> Any:
        if (
            not isinstance(v, dict)
            or set(v) - DEFAULTS.keys()
            or any(type(w) not in (int, float) or not 0 <= w <= 100 for w in v.values())
            or sum((DEFAULTS | v).values()) <= 0
        ):
            raise ValueError("Expected non-negative weights up to 100, with positive total")
        return v


def candidates(ward: str, radius: int, step: int) -> list[dict[str, Any]]:
    # One centre per clipped grid cell and a stable tie-breaker by OSM ID.
    return query(
        f"""
    WITH wards AS ({WARD_SQL}), area AS (
        SELECT ST_Transform(geom,32648) AS geom FROM wards WHERE geo_code=%s
    ), cells AS MATERIALIZED (
        SELECT g.i,g.j,ST_Intersection(g.geom,a.geom) AS geom
        FROM area a CROSS JOIN LATERAL ST_SquareGrid(%s,a.geom) g
        WHERE ST_Intersects(g.geom,a.geom)
    ), targets AS (
        SELECT i,j,ST_Transform(geom,4326) AS cell,
               ST_Transform(ST_PointOnSurface(geom),4326) AS target
        FROM cells WHERE ST_Area(geom)>100
    ), centres AS (
        SELECT t.i,t.j,b.road,b.osm_id,b.pt
        FROM targets t CROSS JOIN LATERAL (
            SELECT r.name AS road,r.osm_id,ST_ClosestPoint(cut.line,t.target) AS pt
            FROM road_segments r CROSS JOIN LATERAL (
                SELECT ST_CollectionExtract(ST_Intersection(r.geom,t.cell),2) AS line
            ) cut
            WHERE r.source_id='osm_roads' AND r.geom && t.cell
            AND r.highway IN ('residential','living_street','unclassified','primary','secondary','tertiary','road')
            AND coalesce(r.access,'yes') IN ('yes','permissive','designated','official')
            AND coalesce(r.foot,'yes') IN ('yes','permissive','designated','official')
            AND NOT ST_IsEmpty(cut.line)
            ORDER BY ST_Distance(cut.line,t.target),r.osm_id LIMIT 1
        ) b
    ), buffers AS MATERIALIZED (
        SELECT i,j,road,osm_id,pt,ST_Buffer(pt::geography,%s,16)::geometry AS zone
        FROM centres,wards w WHERE w.geo_code=%s AND ST_Contains(w.geom,pt)
    )
    SELECT i,j,road,osm_id,ST_X(pt) AS lng,ST_Y(pt) AS lat,ST_AsGeoJSON(zone)::json AS geometry,
        (SELECT COALESCE(sum(ST_Length((CASE WHEN ST_Covers(zone,r.geom) THEN r.geom
                ELSE ST_CollectionExtract(ST_Intersection(zone,r.geom),2) END)::geography)),0)
         FROM road_segments r WHERE r.geom && zone AND r.source_id='osm_roads'
         AND r.highway IN ('residential','living_street','unclassified','primary','secondary','tertiary','road')
         AND coalesce(r.access,'yes') IN ('yes','permissive','designated','official')
         AND coalesce(r.foot,'yes') IN ('yes','permissive','designated','official')) AS access_m
    FROM buffers
    ORDER BY i,j""",
        (ward, step, radius, ward),
    )


def distance(a: dict[str, Any], b: dict[str, Any]) -> float:
    return math.hypot((b["lng"] - a["lng"]) * 103960, (b["lat"] - a["lat"]) * 110720)


def recommend(body: Recommend) -> dict[str, Any]:
    ward = query_one(
        f"""WITH wards AS ({WARD_SQL})
        SELECT name,ST_Area(geom::geography) AS sqm,
           ST_Area(ST_Envelope(ST_Transform(geom,32648))) AS extent,
           EXISTS(SELECT 1 FROM pois p JOIN wards u ON ST_Contains(u.geom,p.geom)
             WHERE p.source_id='osm_pois' AND p.category=%s) AS has_supply
        FROM wards WHERE geo_code=%s""",
        (body.category, body.ward),
    )
    if not ward:
        raise HTTPException(404, "Không tìm thấy xã/phường Hà Nội.")
    if not ward["has_supply"]:
        raise HTTPException(422, "Chưa có dữ liệu ngành để so sánh.")
    step = max(250, math.ceil(math.sqrt(ward["extent"] / 100)))
    zones = candidates(body.ward, body.radius_m, step)
    if not zones:
        raise HTTPException(422, "Chưa tìm được đường công cộng phù hợp trong địa bàn.")
    if body.supply != "osm" and body.category != "cafe":
        raise HTTPException(422, "Nguồn hợp nhất chỉ dùng cho cà phê.")
    metrics(zones)
    apply_catchments(zones, body.supply)
    result = select(zones, body)
    result["supply_label"] = LABEL[body.supply]
    for item in result["results"]:
        for factor in item["evidence"]["factors"]:
            if body.supply != "osm" and factor["indicator"] == "competition":
                factor["source"] = "coffee_" + body.supply
    # Compare the same candidate pool and eligibility policy, changing only competition.
    result["sensitivity"] = None
    weights = DEFAULTS | body.weights
    if (
        result["status"] == "ok"
        and not result["top_tie"]
        and weights["competition"] > 0
        and sum(weights[k] for k in ("population", "anchors", "access")) > 0
    ):
        alternative = select(zones, body.model_copy(update={"weights": {**body.weights, "competition": 0.0}}))
        if alternative["status"] == "ok" and not alternative["top_tie"]:
            first, other = result["results"][0], alternative["results"][0]
            result["sensitivity"] = {
                "scenario": "no_competition",
                "shift_m": round(distance(first, other)),
                "same_top": (first["i"], first["j"]) == (other["i"], other["j"]),
                "alternative": [other["lng"], other["lat"]],
            }
    result.update(
        ward=body.ward,
        name=ward["name"],
        category=body.category,
        radius_m=body.radius_m,
        spacing_m=body.spacing_m,
        grid_m=step,
        population_source="hn_plan 2025",
        attribution="© OpenStreetMap contributors, ODbL 1.0",
        note="Điểm trên tuyến để so sánh trong cùng lần chạy. Vùng tròn theo khoảng cách thẳng, dân số phân bổ đều từng xã. Mật độ POI có thể thiếu. Cần kiểm tra mặt bằng, giá thuê và khả năng tiếp cận.",
    )
    return result


FACTORS = {
    "population": ("hn_plan 2025", "Dân số ước tính theo phần diện tích trong vùng", "người"),
    "anchors": ("osm_pois", "Điểm thu hút ngoài nhóm cạnh tranh", "điểm"),
    "access": ("osm_roads", "Chiều dài đường phù hợp trong vùng", "m"),
    "competition": ("osm_pois", "Điểm cùng nhóm ngành đã ghi nhận", "điểm"),
}


def explanation(
    row: dict[str, Any], ranges: dict[str, tuple[float, float]], weights: dict[str, float], category: str
) -> dict[str, Any]:
    entries = []
    for key, (source, label, unit) in FACTORS.items():
        low, high = ranges[key]
        entries.append(
            {
                "indicator": key,
                "value": row["indicators"][key],
                "source": source,
                "label": label,
                "unit": unit,
                "low": low,
                "high": high,
                "direction": "lower" if key == "competition" else "higher",
                "normalized_weight": round(weights[key] / sum(weights.values()), 6),
                "constant": low == high,
                "points": row["contributions"][key],
            }
        )
    supported = any(not f["constant"] and weights[str(f["indicator"])] > 0 for f in entries)
    status = "insufficient_comparison" if not supported else "exploratory" if row["flags"] else "screening"
    return {
        "status": status,
        "factors": entries,
        "anchor_categories": sorted(ANCHORS - {category}),
        "limits": [
            "Chỉ so trong cùng tập ứng viên. Chỉ tiêu bằng nhau nhận nửa số điểm trọng số.",
            "Dân số phân bổ theo diện tích, đường đo bằng mét. Chưa đo lưu lượng, tiền thuê, sức mua hay doanh thu.",
        ]
        + (["Chưa ghi nhận đối thủ trong nguồn hiện có."] if "no_observed_competitor" in row["flags"] else [])
        + (["Mẫu dưới năm POI, chỉ dùng để tham khảo."] if "sparse_pois" in row["flags"] else []),
    }


def select(zones: list[dict[str, Any]], body: Recommend) -> dict[str, Any]:
    weights = DEFAULTS | body.weights
    total = sum(weights.values())
    eligible = []
    for z in zones:
        counts = z["counts"]
        if (
            not counts
            or not sum(counts.values())
            or z["population_estimate"] is None
            or z["area_coverage"] < 0.9
            or z["area_coverage"] > 1.01
        ):
            continue
        raw = {
            "population": z["population_estimate"],
            "anchors": sum(counts[k] for k in ANCHORS if k != body.category),
            "access": round(z["access_m"]),
            "competition": counts[body.category],
        }
        flags = []
        if raw["competition"] == 0:
            flags.append("no_observed_competitor")
        if sum(counts.values()) < 5:
            flags.append("sparse_pois")
        if body.evidence_only and flags:
            continue
        eligible.append(
            {
                **z,
                "indicators": raw,
                "flags": flags,
                "contributions": {},
                "confidence": "exploratory" if flags else "observed",
            }
        )
    ranges: dict[str, tuple[float, float]] = {}
    for key, w in weights.items():
        if not eligible:
            break
        values = [r["indicators"][key] for r in eligible]
        low, high = min(values), max(values)
        ranges[key] = (low, high)
        for row, v in zip(eligible, values, strict=True):
            relative = (v - low) / (high - low) if high > low else 0.5
            part = (1 - relative if key == "competition" else relative) * 100 * w / total
            row["contributions"][key] = round(part, 4)
    for row in eligible:
        row["score"] = round(sum(row["contributions"].values()), 4)
    eligible.sort(key=lambda z: (-z["score"], z["i"], z["j"]))
    results: list[dict[str, Any]] = []
    for row in eligible:
        if all(distance(prev, row) >= body.spacing_m for prev in results):
            results.append(
                {
                    **row,
                    "rank": len(results) + 1,
                    "evidence": explanation(row, ranges, weights, body.category),
                }
            )
        if len(results) == body.limit:
            break
    return {
        "weights": weights,
        "evidence_only": body.evidence_only,
        "candidate_count": len(zones),
        "eligible_count": len(eligible),
        "top_tie": len(eligible) > 1 and eligible[0]["score"] == eligible[1]["score"],
        "results": results,
        "status": "insufficient_comparison"
        if not results or results[0]["evidence"]["status"] == "insufficient_comparison"
        else "ok",
    }
