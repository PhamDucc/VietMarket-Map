"""Nạp dân số ƯỚC TÍNH cấp xã/phường từ WorldPop (lưới 100 m), gắn nhãn observation_status='modeled'.

Cách tính: cộng giá trị các ô lưới 100 m có tâm nằm trong ranh giới từng xã/phường (ranh giới OSM
trong bảng admin_units). Đây là ước tính từ mô hình của WorldPop, KHÔNG phải số kiểm đếm.

Chuẩn bị: tải file GeoTIFF về data/raw/ (thư mục này nằm trong .gitignore), ví dụ:
  https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/VNM/v1/100m/constrained/vnm_pop_2025_CN_100m_R2025A_v1.tif
Chạy:
  docker compose exec api python -m scripts.load_worldpop
  docker compose exec api python -m scripts.load_worldpop --tif /data/raw/<file>.tif --period 2025
"""
import argparse
import math
import os

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import Window, from_bounds
from shapely import wkb

from .common import connect, ensure_sources, refresh

DEFAULT_TIF = "/data/raw/vnm_pop_2025_CN_100m_R2025A_v1.tif"
QUALITY = "WorldPop R2025A constrained 100m; tổng các ô có tâm nằm trong ranh giới OSM"


def ward_population(src, geom):
    minx, miny, maxx, maxy = geom.bounds
    w = from_bounds(minx, miny, maxx, maxy, src.transform)
    win = Window(math.floor(w.col_off) - 1, math.floor(w.row_off) - 1,
                 math.ceil(w.width) + 3, math.ceil(w.height) + 3)
    arr = src.read(1, window=win, boundless=True, fill_value=0).astype("float64")
    inside = geometry_mask([geom.__geo_interface__], out_shape=arr.shape,
                           transform=src.window_transform(win), invert=True)
    valid = inside & np.isfinite(arr) & (arr > 0)
    if src.nodata is not None:
        valid &= arr != src.nodata
    return float(arr[valid].sum()), int(inside.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tif", default=os.getenv("WORLDPOP_TIF", DEFAULT_TIF))
    ap.add_argument("--period", default="2025", help="năm của lớp WorldPop")
    a = ap.parse_args()
    if not os.path.exists(a.tif):
        raise SystemExit(f"Không thấy {a.tif}. Tải file WorldPop vào data/raw/ trước (xem docstring).")

    conn = connect()
    ensure_sources(conn, ["worldpop"])
    with conn.cursor() as cur:
        cur.execute("SELECT geo_code, name, ST_AsBinary(geom) FROM admin_units WHERE source_id <> 'demo' ORDER BY name")
        units = cur.fetchall()
    if not units:
        raise SystemExit("Chưa có ranh giới xã/phường. Chạy scripts.load_osm trước.")

    rows, total = [], 0.0
    with rasterio.open(a.tif) as src:
        if src.crs and src.crs.to_epsg() != 4326:
            raise SystemExit(f"Raster có CRS {src.crs}, script này chỉ hỗ trợ EPSG:4326.")
        for code, name, g in units:
            pop, n_cells = ward_population(src, wkb.loads(bytes(g)))
            rows.append((code, a.period, round(pop), QUALITY))
            total += pop
            print(f"  {name:<28} {round(pop):>9,} người  ({n_cells} ô)")

    with conn.cursor() as cur:
        cur.execute("DELETE FROM indicator_values WHERE indicator_id='population' AND source_id='worldpop'")
        cur.executemany(
            """INSERT INTO indicator_values
               (indicator_id,geo_code,period,value,unit,source_id,observation_status,quality_flag)
               VALUES ('population',%s,%s,%s,'người','worldpop','modeled',%s)""", rows)
    conn.commit()
    refresh(conn)
    print(f"Đã nạp dân số ước tính cho {len(rows)} xã/phường, tổng ≈ {round(total):,} người "
          f"(WorldPop {a.period}, nhãn 'ước tính').")


if __name__ == "__main__":
    main()
