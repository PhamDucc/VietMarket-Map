"""Đọc lưới dân số WorldPop 100 m và cộng theo ranh giới từng xã/phường.

Đây là ước tính từ mô hình của WorldPop, KHÔNG phải số kiểm đếm.
Tải file GeoTIFF về data/raw/ (không commit), ví dụ:
  https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/VNM/v1/100m/constrained/vnm_pop_2025_CN_100m_R2025A_v1.tif
"""

import math
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.io import DatasetReader
from rasterio.windows import Window, from_bounds
from shapely import wkb
from shapely.geometry.base import BaseGeometry

DEFAULT_TIF_NAME = "vnm_pop_2025_CN_100m_R2025A_v1.tif"
QUALITY = "WorldPop R2025A constrained 100m; tổng các ô có tâm nằm trong ranh giới OSM"


class RasterCoverageError(ValueError):
    """Thiếu ô: giữ tổng ô có giá trị làm chẩn đoán, không coi là dân số toàn phường."""

    def __init__(self, total: int, valid: int, available_sum: float):
        self.total = total
        self.valid = valid
        self.available_sum = available_sum
        super().__init__(f"WorldPop thiếu ô hợp lệ: {valid}/{total}; không thay nodata bằng 0.")


def read_ward_pixels(src: DatasetReader, geom: BaseGeometry):
    """Cùng một mask tâm pixel cho tổng phường và phân bổ theo ô."""
    minx, miny, maxx, maxy = geom.bounds
    w = from_bounds(minx, miny, maxx, maxy, src.transform)
    win = Window(
        math.floor(w.col_off) - 1, math.floor(w.row_off) - 1, math.ceil(w.width) + 3, math.ceil(w.height) + 3
    )
    masked = src.read(1, window=win, boundless=True, masked=True)
    arr = masked.astype("float64").filled(np.nan)
    inside = geometry_mask(
        [geom.__geo_interface__], out_shape=arr.shape, transform=src.window_transform(win), invert=True
    )
    valid = inside & np.isfinite(arr) & (arr >= 0)
    if src.nodata is not None:
        valid &= arr != src.nodata
    return arr, inside, valid, win


def ward_population(src: DatasetReader, geom: BaseGeometry) -> tuple[float, int]:
    """Tổng dân số các ô có tâm nằm trong ranh giới, và số ô đã cộng."""
    arr, inside, valid, _ = read_ward_pixels(src, geom)
    if not inside.any() or np.any(inside & ~valid):
        raise RasterCoverageError(int(inside.sum()), int(valid.sum()), float(arr[valid].sum()))
    return float(arr[valid].sum()), int(inside.sum())


def grid_populations(tif: Path, geom: BaseGeometry):
    """Chuyển tâm pixel sang UTM48N một lần rồi gán duy nhất bằng floor."""
    from rasterio.transform import xy
    from rasterio.warp import transform

    from pipelines.transform.grid import aggregate_pixels

    with rasterio.open(tif) as src:
        if not src.crs or src.crs.to_epsg() != 4326 or src.transform.b or src.transform.d:
            raise ValueError("Cần raster EPSG:4326 không xoay.")
        arr, inside, valid, win = read_ward_pixels(src, geom)
        rows, cols = np.nonzero(inside)
        if not len(rows):
            return {}
        xs, ys = xy(src.window_transform(win), rows, cols, offset="center")
        east, north = transform(src.crs, "EPSG:32648", xs, ys)
        return aggregate_pixels(
            (x, y, float(arr[r, c]) if valid[r, c] else None)
            for x, y, r, c in zip(east, north, rows, cols, strict=True)
        )


def populations(tif: Path, units: list[tuple[str, str, bytes]]) -> Iterator[tuple[str, str, float, int]]:
    """units: (geo_code, tên, WKB ranh giới) -> (geo_code, tên, dân số ước tính, số ô)."""
    with rasterio.open(tif) as src:
        if not src.crs or src.crs.to_epsg() != 4326:
            raise SystemExit(f"Raster có CRS {src.crs}, pipeline này chỉ hỗ trợ EPSG:4326.")
        if src.transform.b != 0 or src.transform.d != 0:
            raise ValueError("Chưa hỗ trợ raster xoay.")
        for code, name, g in units:
            pop, n_cells = ward_population(src, wkb.loads(bytes(g)))
            yield code, name, pop, n_cells
