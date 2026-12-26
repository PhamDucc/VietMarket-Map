"""Reproduce the ranking stability check offline using the published 126-ward matrix."""

import json
from pathlib import Path

from app.services.weight_stability import weight_stability
from pipelines.load.common import DATA_DIR
from pipelines.location_match import read


def matrix_report(root: Path = DATA_DIR):
    raw = read(root / "exports/hanoi/ma_tran_126.csv")
    if len(raw) != 126:
        raise ValueError("Expected all 126 wards")
    rows = [
        dict(
            geo_code=r["ma_xa"],
            name=r["ten"],
            area_km2=float(r["km2"]),
            population=int(r["dan_so_2025"]),
            n_cafe=int(r["cafe"]) or None,
            n_education=int(r["giao_duc"]),
            n_office=int(r["van_phong"]),
            n_transit=int(r["giao_thong"]),
            n_poi=int(r["poi"]),
            demand_index=None,
        )
        for r in raw
    ]
    return weight_stability(rows)


if __name__ == "__main__":
    print(json.dumps(matrix_report(), ensure_ascii=False, indent=2))
