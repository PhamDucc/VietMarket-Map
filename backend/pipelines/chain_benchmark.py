"""Per-chain holdout benchmark against density and supply baselines across Hanoi."""

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.services.address_parts import fold
from app.services.scoring import score_all

BRANDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Highlands Coffee", re.compile(r"^highlands coffee(?:\b|$)")),
    ("The Coffee House", re.compile(r"^the coffee house(?:\b|$)")),
    ("Phúc Long", re.compile(r"^phuc long(?:\b|$)")),
    ("Cộng Cà Phê", re.compile(r"^cong ca ?phe(?:\b|$)")),
)

MIN_WARDS = 5


def _num(value: Any, *, positive: bool = False, nonneg: bool = False) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    if positive and value <= 0:
        return None
    if nonneg and value < 0:
        return None
    return value


def _point_name(point: Any) -> str:
    if not isinstance(point, Mapping):
        return ""
    name = point.get("name")
    return fold(name) if isinstance(name, str) else ""


def _prepare(
    wards: Iterable[Mapping[str, Any]] | None,
    points: Mapping[str, Sequence[Mapping[str, Any]]] | None,
) -> list[tuple[Mapping[str, Any], str, list[str]]] | None:
    if wards is None or not isinstance(points, Mapping):
        return None
    ward_list = list(wards)
    if not ward_list:
        return None

    prepared: list[tuple[Mapping[str, Any], str, list[str]]] = []
    seen_codes: set[str] = set()
    for ward in ward_list:
        if not isinstance(ward, Mapping):
            return None
        code = ward.get("code")
        count = ward.get("count")
        if (
            not isinstance(code, str)
            or not code
            or code in seen_codes
            or isinstance(count, bool)
            or not isinstance(count, int)
            or count < 0
        ):
            return None
        sample = points.get(code, [])
        if not isinstance(sample, Sequence) or isinstance(sample, str | bytes):
            return None
        if len(sample) != count:
            return None
        seen_codes.add(code)
        prepared.append((ward, code, [_point_name(point) for point in sample]))
    return prepared


def _top_hits(
    codes: Sequence[str],
    values: Mapping[str, float],
    held: Mapping[str, int],
    top: int,
) -> int:
    ordered = sorted(codes, key=lambda code: (-values[code], code))
    return sum(held[code] for code in ordered[:top])


def _evaluate_brand(
    brand: str,
    pattern: re.Pattern[str],
    prepared: Sequence[tuple[Mapping[str, Any], str, list[str]]],
) -> dict[str, Any] | None:
    areas: list[dict[str, Any]] = []
    held: dict[str, int] = {}
    for ward, code, names in prepared:
        withheld = sum(bool(pattern.match(name)) for name in names)
        other = len(names) - withheld
        area_km2 = _num(ward.get("area"), positive=True)
        population = _num(ward.get("population"), positive=True)
        if other <= 0 or area_km2 is None or population is None:
            continue
        name = ward.get("name")
        held[code] = withheld
        areas.append(
            dict(
                geo_code=code,
                name=name if isinstance(name, str) and name else code,
                area_km2=area_km2,
                population=population,
                n_cafe=other,
                n_education=_num(ward.get("education"), nonneg=True),
                n_office=_num(ward.get("office"), nonneg=True),
                n_transit=_num(ward.get("transit"), nonneg=True),
                demand_index=None,
            )
        )

    if len(areas) < MIN_WARDS or not any(held.values()):
        return None

    scores: dict[str, float] = {}
    for row in score_all(areas):
        if not row.get("eligible"):
            continue
        result_code = row.get("geo_code")
        score = _num(row.get("score"))
        if isinstance(result_code, str) and score is not None:
            scores[result_code] = float(score)

    eligible_areas = [area for area in areas if area["geo_code"] in scores]
    if len(eligible_areas) < MIN_WARDS:
        return None

    codes = [area["geo_code"] for area in eligible_areas]
    sample_total = sum(held[code] for code in codes)
    if sample_total <= 0:
        return None

    top = (len(codes) + 4) // 5
    density_values = {
        area["geo_code"]: float(area["population"]) / float(area["area_km2"]) for area in eligible_areas
    }
    supply_values = {
        area["geo_code"]: float(area["n_cafe"]) / float(area["area_km2"]) for area in eligible_areas
    }
    return dict(
        brand=brand,
        sample=sample_total,
        top=top,
        eligible=len(codes),
        density=_top_hits(codes, density_values, held, top),
        supply=_top_hits(codes, supply_values, held, top),
        model=_top_hits(codes, scores, held, top),
    )


def benchmark(
    wards: Iterable[Mapping[str, Any]] | None,
    points: Mapping[str, Sequence[Mapping[str, Any]]] | None,
) -> dict[str, list[dict[str, Any]]]:
    """Compare per-chain top-20% hits across population density, other-cafe supply, and score_all."""
    prepared = _prepare(wards, points)
    if prepared is None:
        return {"rows": []}

    rows: list[dict[str, Any]] = []
    for brand, pattern in BRANDS:
        row = _evaluate_brand(brand, pattern, prepared)
        if row is not None:
            rows.append(row)
    return {"rows": rows}
