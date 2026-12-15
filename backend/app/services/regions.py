"""Nghiệp vụ địa bàn: GeoJSON để tô màu, hồ sơ khu vực kèm ghi chú dữ liệu thiếu."""

import json
from typing import Any

from app.db.session import Row
from app.repositories import regions as repo


def _densities(r: Row) -> None:
    if not r["n_poi"] and r.get("poi_coverage_status") != "complete":
        r["cafe_density"] = r["anchor_density"] = None
        return
    area = r["area_km2"] or 0
    r["cafe_density"] = r["n_cafe"] / area if area else None
    r["anchor_density"] = (r["n_education"] + r["n_office"] + r["n_transit"]) / area if area else None


def feature_collection(level: str | None = None, parent: str | None = None) -> dict[str, Any]:
    feats = []
    for r in repo.with_geometry(level, parent):
        geom = r.pop("geometry")
        _densities(r)
        feats.append({"type": "Feature", "geometry": geom, "properties": r})
    return {"type": "FeatureCollection", "features": feats}


def data_notes(r: Row) -> list[str]:
    """Ghi chú hiện ngay tại hồ sơ: chỗ nào thiếu, chỗ nào là ước tính (mục 4.1 tuần 1)."""
    notes = []
    if (r.get("geography_version") or "").startswith("catalog-2025-07-01_osm-"):
        notes.append(
            "Mã theo danh mục 01/07/2025; hình học OSM tải năm 2026, chưa xác minh hiệu lực lịch sử. Diện tích hình không phải diện tích đất liền chính thức."
        )
    if r.get("poi_coverage_status", "unknown") != "complete":
        notes.append("Chưa xác nhận độ phủ POI đầy đủ; số điểm đã nạp không phải tổng số cơ sở của địa bàn.")
    if r["population"] is None:
        notes.append("Chưa có dữ liệu dân số cho địa bàn này.")
    elif r["pop_status"] == "demo":
        notes.append("Dân số là dữ liệu demo, không dùng để kết luận.")
    elif r["pop_status"] == "modeled":
        notes.append("Dân số là ước tính từ mô hình, không phải số kiểm đếm.")
    if r.get("pop_quality_flag"):
        quality = json.loads(r["pop_quality_flag"])
        notes.append("Dân số trung bình theo nguồn công bố; chưa xác nhận trạng thái sơ bộ/chính thức.")
        if r.get("level") == "quoc_gia":
            notes.append("Tổng dẫn xuất từ các tỉnh cùng kỳ, không phải bản sao dòng cả nước công bố.")
            if quality.get("missing_codes"):
                notes.append(
                    f"Thiếu {len(quality['missing_codes'])} tỉnh trong batch; không công bố tổng một phần."
                )
    if r["demand_index"] is None:
        notes.append("Chưa có khảo sát nhu cầu khách hàng.")
    if r["n_poi"] and r["n_verified"] == 0:
        notes.append(
            "Điểm bán lấy từ dữ liệu mở và chưa xác minh thực địa; có thể thiếu cửa hàng chưa được nhập."
        )
    return notes


def profile(geo_code: str) -> Row | None:
    r = repo.get(geo_code)
    if not r:
        return None
    _densities(r)
    r["notes"] = data_notes(r)
    r["sources"] = repo.sources_for(geo_code)
    return r


def search_places(q: str, limit: int = 8) -> dict[str, Any]:
    q = q.strip()
    results = repo.search(q, limit) if q else []
    message = None
    if q and not results:
        message = "Không có địa bàn khớp trong dữ liệu đã nạp. Thử gõ không dấu hoặc nhập mã địa bàn."
    return {"query": q, "results": results, "message": message}
