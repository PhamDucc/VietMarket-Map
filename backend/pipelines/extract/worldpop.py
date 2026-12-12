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


def ward_population(src: DatasetReader, geom: BaseGeometry) -> tuple[float, int]:
    """Tổng dân số các ô có tâm nằm trong ranh giới, và số ô đã cộng."""
    minx, miny, maxx, maxy = geom.bounds
    w = from_bounds(minx, miny, maxx, maxy, src.transform)
    win = Window(
        math.floor(w.col_off) - 1, math.floor(w.row_off) - 1, math.ceil(w.width) + 3, math.ceil(w.height) + 3
    )
    arr = src.read(1, window=win, boundless=True, fill_value=0).astype("float64")
    inside = geometry_mask(
        [geom.__geo_interface__], out_shape=arr.shape, transform=src.window_transform(win), invert=True
    )
    valid = inside & np.isfinite(arr) & (arr > 0)
    if src.nodata is not None:
        valid &= arr != src.nodata
    return float(arr[valid].sum()), int(inside.sum())


def populations(tif: Path, units: list[tuple[str, str, bytes]]) -> Iterator[tuple[str, str, float, int]]:
    """units: (geo_code, tên, WKB ranh giới) -> (geo_code, tên, dân số ước tính, số ô)."""
    with rasterio.open(tif) as src:
        if src.crs and src.crs.to_epsg() != 4326:
            raise SystemExit(f"Raster có CRS {src.crs}, pipeline này chỉ hỗ trợ EPSG:4326.")
        for code, name, g in units:
            pop, n_cells = ward_population(src, wkb.loads(bytes(g)))
            yield code, name, pop, n_cells
