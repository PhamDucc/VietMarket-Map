"""Nghiệp vụ địa bàn: GeoJSON để tô màu, hồ sơ khu vực kèm ghi chú dữ liệu thiếu."""

from typing import Any

from app.db.session import Row
from app.repositories import regions as repo
from app.services.market_gaps import market_gaps

POI_COUNTS = ("n_cafe", "n_education", "n_office", "n_transit", "n_poi")


def _densities(r: Row) -> None:
    # Điểm chỉ thu thập ở Hà Nội: tỉnh khác và cả nước là chưa có dữ liệu, không phải 0 quán
    if r["level"] == "quoc_gia" or (r["level"] == "tinh" and not r["n_poi"]):
        r.update(dict.fromkeys(POI_COUNTS))
    # Cùng quy ước với bảng xếp hạng: nguồn mở không ghi quán nào là thiếu dữ liệu, không phải 0 quán
    if r["level"] == "xa_phuong" and r.get("geography_version") == "VN-2025" and r["n_cafe"] == 0:
        r["n_cafe"] = None
    if (
        r.get("geo_code") == "01"
        and r.get("geography_version") == "VN-2025"
        and r.get("population") is None
        and (total := repo.hanoi_population())
    ):
        r.update(
            population=total["population"], pop_status="reference", pop_period="2025", pop_source="hn_plan"
        )
    area = r["area_km2"] or 0
    r["population_density"] = r["population"] / area if area and r["population"] is not None else None
    counted = area and r["n_poi"] is not None
    r["cafe_density"] = r["n_cafe"] / area if counted and r["n_cafe"] is not None else None
    r["anchor_density"] = (r["n_education"] + r["n_office"] + r["n_transit"]) / area if counted else None


def cafe_gaps() -> dict[str, float]:
    """Số quán còn thiếu để bằng mức chung Hà Nội theo dân số; 0 là đã bằng hoặc nhiều hơn.

    Bỏ nơi OSM chưa ghi nhận quán nào: có thể do thiếu dữ liệu, không phải thiếu quán.
    """
    rows = market_gaps("cafe")["results"]
    return {r["geo_code"]: round(max(0.0, r["gap"]), 1) for r in rows if r["confidence"] == "observed"}


def feature_collection(level: str | None = None, parent: str | None = None) -> dict[str, Any]:
    feats = []
    gaps = cafe_gaps() if level in (None, "xa_phuong") else {}
    for r in repo.with_geometry(level, parent):
        geom = r.pop("geometry")
        _densities(r)
        r["cafe_gap"] = gaps.get(r["geo_code"])
        feats.append({"type": "Feature", "geometry": geom, "properties": r})
    return {"type": "FeatureCollection", "features": feats}


def data_notes(r: Row) -> list[str]:
    """Ghi chú hiện ngay tại hồ sơ: chỗ nào thiếu, chỗ nào là ước tính (mục 4.1 tuần 1)."""
    notes = []
    if r["population"] is None:
        notes.append("Chưa có dữ liệu dân số cho địa bàn này.")
    elif r["pop_status"] == "demo":
        notes.append("Dân số là dữ liệu demo, không dùng để kết luận.")
    elif r["pop_status"] == "reference":
        plan = r.get("pop_source") == "hn_plan"
        notes.append(
            "Dân số tham chiếu theo đề án năm 2025."
            if plan
            else "Dân số là số tham chiếu, xem nguồn bên dưới."
        )
    elif r["pop_status"] == "modeled":
        notes.append("Dân số là ước tính từ mô hình, không phải số kiểm đếm.")
    if r["demand_index"] is None:
        notes.append("Nhu cầu khách hàng được xem xét gián tiếp qua dữ liệu thứ cấp.")
    if r["n_poi"] is None:
        notes.append("Quán, trường học, văn phòng, bến xe mới thu thập trong Hà Nội.")
    elif r["n_cafe"] is None:
        notes.append("OpenStreetMap chưa ghi quán cà phê nào ở đây, không có nghĩa là không có quán.")
    elif r["n_poi"] and r["n_verified"] == 0:
        notes.append("Điểm bán theo nguồn mở có thể thiếu hoặc chưa cập nhật.")
    return notes


def profile(geo_code: str) -> Row | None:
    r = repo.get(geo_code)
    if not r:
        return None
    _densities(r)
    r["notes"] = data_notes(r)
    r["sources"] = repo.sources_for(geo_code)
    r["parents"] = repo.parents(geo_code)
    r["children"] = repo.children(geo_code)
    if geo_code == "01" and r.get("pop_source") == "hn_plan":
        r["notes"].append("Tổng dẫn xuất từ 126 xã/phường theo cùng phiên bản VN-2025.")
    return r


def search_places(q: str, limit: int = 8, kind: str = "region", extended: bool = False) -> dict[str, Any]:
    q = q.strip()
    results = []
    if q:
        results = repo.search(q, limit, kind, True) if extended else repo.search(q, limit, kind)
    if extended and kind in {"all", "company"}:
        from app.services.directory_map import locate_results

        locate_results(results)
    message = None
    if q and not results:
        message = (
            "Không có địa bàn khớp trong dữ liệu đã nạp. Thử gõ không dấu hoặc nhập mã địa bàn."
            if kind == "region"
            else "Không có địa bàn khớp. Không tìm thấy doanh nghiệp, đường hoặc POI phù hợp. Thử gõ không dấu."
            if kind == "all" and extended
            else "Không có kết quả phù hợp với bộ lọc."
        )
    return {"query": q, "results": results, "message": message}
