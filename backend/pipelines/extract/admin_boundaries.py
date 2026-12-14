"""Đọc bản xuất danh mục và GeoJSON tại máy; không tải lại nguồn ngầm."""

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

CATALOG = Path(__file__).resolve().parents[1] / "catalogs/admin_2025-07-01.csv"
OFFICIAL_URL = "https://danhmuchanhchinh.nso.gov.vn/"


def read_catalog(path: Path = CATALOG) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    codes = [r["geo_code"] for r in rows]
    if len(codes) != len(set(codes)):
        raise ValueError("Danh mục có mã trùng.")
    provinces = {r["geo_code"] for r in rows if r["level"] == "tinh"}
    if len(provinces) != 34 or len(rows) != 35:
        raise ValueError("Cần đủ 34 tỉnh và duy nhất phường thí điểm.")
    for row in rows:
        width = 2 if row["level"] == "tinh" else 5
        if not row["geo_code"].isdigit() or len(row["geo_code"]) != width:
            raise ValueError("Mã phải là chuỗi giữ số 0 đầu.")
        if row["parent_code"] != ("VN" if width == 2 else "01"):
            raise ValueError("Sai cấp cha trong danh mục.")
    ward = next((r for r in rows if r["geo_code"] == "00166"), None)
    if not ward or ward["level"] != "xa_phuong":
        raise ValueError("Thiếu phường Cầu Giấy 00166.")
    return rows


def read_geojson(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("type") != "FeatureCollection":
        raise ValueError(f"{path.name}: cần FeatureCollection.")
    crs = data.get("crs", {}).get("properties", {}).get("name", "")
    if crs and crs not in ("EPSG:4326", "urn:ogc:def:crs:OGC:1.3:CRS84"):
        raise ValueError(f"{path.name}: CRS chưa hỗ trợ: {crs}.")
    return data


def file_manifest(path: Path, *, kind: str, accessed_at: str) -> dict[str, Any]:
    return {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
        "kind": kind,
        "url": OFFICIAL_URL if kind == "official_catalog" else "https://overpass-turbo.eu/",
        "accessed_at": accessed_at,
        "license": "Chưa xác định điều khoản tái sử dụng" if kind == "official_catalog" else "ODbL 1.0",
        "crs": None if kind == "official_catalog" else "EPSG:4326 (GeoJSON longitude, latitude)",
    }
