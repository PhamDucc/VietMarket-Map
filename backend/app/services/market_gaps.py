"""Phân tích khoảng trống thị trường (Market Gap Analysis) cho các xã, phường Hà Nội (VN-2025).

So sánh số lượng POI nguồn mở (`osm_pois`) theo từng nhóm ngành với mức bình quân
toàn thành phố tính trên dân số tham chiếu năm 2025 (`hn_plan`). Kết quả chỉ phản ánh
chênh lệch nguồn cung tương đối trong dữ liệu OSM, KHÔNG khẳng định nhu cầu thực,
sức mua hay doanh thu tại địa bàn.
"""

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.db.session import Row, query
from app.services.market_area import CATEGORIES

DEFAULT_CATEGORY = "cafe"
HANOI_PARENT_CODE = "01"
GEOGRAPHY_VERSION = "VN-2025"
POPULATION_SOURCE = "hn_plan"
POPULATION_PERIOD = "2025"
POI_SOURCE = "osm_pois"
WARD_CODE_RE = re.compile(r"^[0-9]{5}$")

NOTE = (
    "Chỉ tiêu chênh lệch chỉ so sánh mật độ POI nguồn mở (osm_pois) theo dân số tham chiếu 2025 "
    "(hn_plan) với mức bình quân Hà Nội. Giá trị gap dương chỉ phản ánh mức thấp hơn tương đối "
    "trong dữ liệu OSM, KHÔNG khẳng định nhu cầu thực, sức mua, doanh thu hay khả năng sinh lời."
)
BENCHMARK_BASIS = (
    "Tỷ lệ POI ngành trên mỗi cư dân toàn thành phố = tổng số POI ngành (osm_pois) / tổng dân số "
    "(hn_plan, 2025) trên tập xã, phường Hà Nội (01, VN-2025) có đủ dân số và ít nhất 1 POI osm_pois."
)
DEFAULT_SOURCES: tuple[dict[str, str | None], ...] = (
    {
        "source_id": POPULATION_SOURCE,
        "name": "Dân số tham chiếu theo đề án Hà Nội 2025",
        "license": None,
        "geo_level": "xa_phuong",
        "url": None,
        "note": "Dữ liệu dân số tham chiếu năm 2025 (VN-2025).",
    },
    {
        "source_id": POI_SOURCE,
        "name": "Điểm quan tâm OpenStreetMap (osm_pois)",
        "license": "ODbL",
        "geo_level": "point",
        "url": "https://www.openstreetmap.org",
        "note": "Chỉ tính các POI có hình học nằm trọn trong đúng một xã, phường.",
    },
)


class InvalidParameterError(ValueError):
    """Tham số truy vấn không hợp lệ."""


class WardNotFoundError(LookupError):
    """Không tìm thấy xã, phường theo mã yêu cầu trong tập dữ liệu Hà Nội."""


@dataclass(frozen=True, slots=True)
class _WardRecord:
    geo_code: str
    name: str
    residents: float | None
    area_km2: float | None
    observed: int
    total_pois: int
    has_pop: bool
    has_pois: bool

    @property
    def has_baseline(self) -> bool:
        return self.has_pop and self.has_pois


def validate_category(category: str) -> str:
    if not isinstance(category, str) or category not in CATEGORIES:
        allowed = ", ".join(CATEGORIES)
        raise InvalidParameterError(f"Ngành '{category}' không hợp lệ. Chỉ chấp nhận: {allowed}.")
    return category


def validate_ward(ward: str | None) -> str | None:
    if ward is None:
        return None
    if not isinstance(ward, str) or not WARD_CODE_RE.fullmatch(ward):
        raise InvalidParameterError("Mã xã, phường phải gồm đúng 5 chữ số.")
    return ward


def _finite_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    v = float(value)
    return v if math.isfinite(v) else None


def _non_negative_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Trường '{field}' phải là số nguyên không âm.")
    return value


def _clean_float(value: float, digits: int = 4) -> float:
    rounded = round(value, digits)
    return 0.0 if rounded == 0.0 else rounded


def load_ward_poi_stats(category: str) -> list[Row]:
    """Đọc số lượng POI `osm_pois` và dân số `hn_plan` 2025 cho các xã, phường Hà Nội (VN-2025)."""
    validated = validate_category(category)
    sql = """
        WITH wards AS (
            SELECT a.geo_code,
                   a.name,
                   ST_Area(a.geom::geography) / 1e6 AS area_km2,
                   a.geom,
                   p.value::float8 AS residents
            FROM admin_units a
            LEFT JOIN indicator_values p
                ON p.geo_code = a.geo_code
                AND p.indicator_id = 'population'
                AND p.period = %s
                AND p.source_id = %s
                AND p.geography_version = a.geography_version
            WHERE a.parent_code = %s
                AND a.level = 'xa_phuong'
                AND a.geography_version = %s
        ),
        poi_matches AS (
            SELECT poi.id,
                   poi.category,
                   min(w.geo_code) AS geo_code
            FROM pois poi
            JOIN wards w ON ST_Contains(w.geom, poi.geom)
            WHERE poi.source_id = %s
                AND poi.geom IS NOT NULL
                AND NOT ST_IsEmpty(poi.geom)
            GROUP BY poi.id, poi.category
            HAVING count(*) = 1
        ),
        poi_counts AS (
            SELECT geo_code,
                   count(*) FILTER (WHERE category = %s)::int AS observed,
                   count(*)::int AS total_pois
            FROM poi_matches
            GROUP BY geo_code
        )
        SELECT w.geo_code,
               w.name,
               w.residents,
               w.area_km2,
               coalesce(c.observed, 0)::int AS observed,
               coalesce(c.total_pois, 0)::int AS total_pois
        FROM wards w
        LEFT JOIN poi_counts c USING (geo_code)
        ORDER BY w.geo_code
    """
    params = (
        POPULATION_PERIOD,
        POPULATION_SOURCE,
        HANOI_PARENT_CODE,
        GEOGRAPHY_VERSION,
        POI_SOURCE,
        validated,
    )
    return query(sql, params)


def load_sources() -> list[Row]:
    """Đọc thông tin nguồn dữ liệu cho ranh giới Hà Nội, dân số `hn_plan` và `osm_pois`."""
    sql = """
        SELECT source_id, name, license, geo_level, url, note
        FROM sources
        WHERE source_id = ANY(%s)
            OR source_id IN (
                SELECT DISTINCT source_id
                FROM admin_units
                WHERE parent_code = %s
                    AND level = 'xa_phuong'
                    AND geography_version = %s
                    AND source_id IS NOT NULL
            )
        ORDER BY source_id
    """
    params = ([POPULATION_SOURCE, POI_SOURCE], HANOI_PARENT_CODE, GEOGRAPHY_VERSION)
    return query(sql, params)


def _normalize_row(row: Mapping[str, Any]) -> _WardRecord:
    residents = _finite_or_none(row.get("residents"))
    area_km2 = _finite_or_none(row.get("area_km2"))
    observed = _non_negative_int(row.get("observed"), "observed")
    total_pois = _non_negative_int(row.get("total_pois"), "total_pois")
    if observed > total_pois:
        raise ValueError(f"Số POI ngành ({observed}) vượt tổng POI ({total_pois}) tại {row['geo_code']}.")
    return _WardRecord(
        geo_code=str(row["geo_code"]),
        name=str(row["name"]),
        residents=residents,
        area_km2=area_km2,
        observed=observed,
        total_pois=total_pois,
        has_pop=residents is not None and residents > 0,
        has_pois=total_pois > 0,
    )


def analyze_market_gaps(
    rows: Sequence[Mapping[str, Any]],
    *,
    category: str = DEFAULT_CATEGORY,
    ward: str | None = None,
    sources: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Tính chênh lệch cung tương đối `gap = expected - observed` trên tập dữ liệu đã nạp (hàm thuần)."""
    validated_category = validate_category(category)
    validated_ward = validate_ward(ward)

    records = [_normalize_row(row) for row in rows]
    benchmark_wards = [r for r in records if r.has_baseline]
    benchmark_residents = sum(r.residents for r in benchmark_wards if r.residents is not None)
    benchmark_observed = sum(r.observed for r in benchmark_wards)
    category_empty = benchmark_observed == 0
    can_rank = bool(benchmark_wards) and benchmark_residents > 0 and not category_empty
    rate_per_resident = (benchmark_observed / benchmark_residents) if can_rank else None
    rate_per_10k = _clean_float(rate_per_resident * 10000.0) if rate_per_resident is not None else None

    results: list[dict[str, Any]] = []
    missing_pop_count = 0
    missing_pois_count = 0
    for rec in records:
        missing: list[str] = []
        ward_warnings: list[str] = []
        if not rec.has_pop:
            missing_pop_count += 1
            missing.append("residents")
            ward_warnings.append(
                "Thiếu dân số tham chiếu hn_plan 2025 hợp lệ; loại khỏi chuẩn toàn thành phố và bảng xếp hạng."
            )
        if not rec.has_pois:
            missing_pois_count += 1
            missing.append("osm_pois")
            ward_warnings.append(
                "Không có POI osm_pois nằm trọn trong duy nhất xã, phường này; loại khỏi chuẩn toàn thành phố và bảng xếp hạng."
            )
        if rec.has_baseline and category_empty:
            missing.append("category_pois")
            ward_warnings.append(
                f"Ngành '{validated_category}' không có POI osm_pois nào trong tập chuẩn toàn thành phố; chưa xếp hạng."
            )

        if rec.has_pois and not rec.observed and not category_empty:
            ward_warnings.append("Chưa ghi nhận POI ngành trong OSM. Nguồn cung thực tế có thể cao hơn.")
        expected_val: float | None
        gap_val: float | None
        if rec.has_baseline and rate_per_resident is not None and rec.residents is not None:
            eligible = True
            expected_val = _clean_float(rate_per_resident * rec.residents)
            gap_val = _clean_float(expected_val - rec.observed)
        else:
            eligible = False
            expected_val = None
            gap_val = None

        results.append(
            {
                "geo_code": rec.geo_code,
                "name": rec.name,
                "residents": rec.residents,
                "area_km2": rec.area_km2,
                "observed": rec.observed,
                "total_pois": rec.total_pois,
                "expected": expected_val,
                "gap": gap_val,
                "rank": None,
                "eligible": eligible,
                "confidence": "insufficient"
                if not eligible
                else "observed"
                if rec.observed
                else "exploratory",
                "observed_rank": None,
                "missing": missing,
                "warnings": ward_warnings,
            }
        )

    results.sort(key=lambda r: (not r["eligible"], 0.0 if r["gap"] is None else -r["gap"], r["geo_code"]))
    prev_gap: float | None = None
    prev_rank = 0
    for idx, item in enumerate(results, start=1):
        if not item["eligible"]:
            item["rank"] = None
            continue
        if prev_gap is not None and item["gap"] == prev_gap:
            item["rank"] = prev_rank
        else:
            item["rank"] = idx
            prev_rank = idx
            prev_gap = item["gap"]

    reliable = [r for r in results if r["confidence"] == "observed"]
    for index, row in enumerate(reliable):
        row["observed_rank"] = (
            reliable[index - 1]["observed_rank"]
            if index and reliable[index - 1]["gap"] == row["gap"]
            else index + 1
        )
    eligible_count = sum(1 for r in results if r["eligible"])
    global_warnings: list[str] = []
    if not records:
        global_warnings.append("Chưa có xã, phường Hà Nội (01, VN-2025) trong dữ liệu.")
    if missing_pop_count:
        global_warnings.append(
            f"Đã loại {missing_pop_count} xã, phường thiếu dân số hn_plan 2025 khỏi chuẩn và bảng xếp hạng."
        )
    if missing_pois_count:
        global_warnings.append(
            f"Đã loại {missing_pois_count} xã, phường chưa có POI osm_pois hợp lệ khỏi chuẩn và bảng xếp hạng."
        )
    if benchmark_wards and category_empty:
        global_warnings.append(
            f"Ngành '{validated_category}' hoàn toàn rỗng trên tập chuẩn toàn thành phố; không thực hiện xếp hạng."
        )

    if validated_ward is not None:
        filtered = [r for r in results if r["geo_code"] == validated_ward]
        if not filtered:
            raise WardNotFoundError(
                f"Không tìm thấy xã/phường '{validated_ward}' trong dữ liệu Hà Nội ({HANOI_PARENT_CODE}, {GEOGRAPHY_VERSION})."
            )
    else:
        filtered = results

    resolved_sources = [dict(s) for s in sources] if sources else [dict(s) for s in DEFAULT_SOURCES]

    return {
        "category": validated_category,
        "ward": validated_ward,
        "geography_version": GEOGRAPHY_VERSION,
        "parent_code": HANOI_PARENT_CODE,
        "population_source": POPULATION_SOURCE,
        "period": POPULATION_PERIOD,
        "poi_source": POI_SOURCE,
        "total_wards": len(results),
        "eligible_wards": eligible_count,
        "excluded_wards": len(results) - eligible_count,
        "benchmark": {
            "eligible_wards": eligible_count,
            "benchmark_wards": len(benchmark_wards),
            "total_residents": benchmark_residents,
            "total_observed": benchmark_observed,
            "rate_per_resident": rate_per_resident,
            "rate_per_10k_residents": rate_per_10k,
            "category_empty": category_empty,
            "basis": BENCHMARK_BASIS,
        },
        "warnings": global_warnings,
        "note": NOTE,
        "sources": resolved_sources,
        "results": filtered,
    }


def market_gaps(category: str = DEFAULT_CATEGORY, ward: str | None = None) -> dict[str, Any]:
    """Tải dữ liệu từ PostGIS và tính kết quả phân tích khoảng trống thị trường cho Hà Nội."""
    validated_category = validate_category(category)
    validated_ward = validate_ward(ward)
    rows = load_ward_poi_stats(validated_category)
    sources = load_sources()
    return analyze_market_gaps(rows, category=validated_category, ward=validated_ward, sources=sources)
