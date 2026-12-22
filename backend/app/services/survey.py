"""Vùng khảo sát vẽ tay: đếm điểm và ước tính dân số trong vùng (mục 2.2 tuần 1)."""

import json
from typing import Any

from app.db.session import query
from app.repositories import pois as pois_repo
from app.repositories import stats as stats_repo
from app.repositories.company_index import DIRECTORY
from app.services.market_area import CATEGORIES

POP_NOTE = "Ước tính theo tỷ lệ diện tích giao với từng phường, không phải số kiểm đếm"
POP_NOTE_MISSING = "; một số phường chưa có dữ liệu dân số nên con số thấp hơn thực tế"


def count_in_polygon(polygon: dict[str, Any]) -> dict[str, Any]:
    gj = json.dumps(polygon)
    by_cat = {c: 0 for c in CATEGORIES}
    by_cat.update({r["category"]: r["n"] for r in pois_repo.count_in_polygon(gj)})
    pop = stats_repo.population_in_polygon(gj)
    sites = query(
        f"""WITH d AS ({DIRECTORY}), shape AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s),4326) AS area)
        SELECT tier,count(*) AS sites FROM d,shape WHERE ST_Covers(area,point_geom) GROUP BY tier""",
        (gj,),
    )
    return {
        "company_sites_by_tier": dict.fromkeys(("V", "A", "B", "C", "I", "E"), 0)
        | {r["tier"]: r["sites"] for r in sites},
        "counts": by_cat,
        "area_km2": pop["area_km2"] if pop else stats_repo.polygon_area_km2(gj),
        "population_estimate": pop["pop_est"] if pop else None,
        "population_note": POP_NOTE + (POP_NOTE_MISSING if pop and pop["n_missing"] else ""),
        "wards_touched": pop["n_wards"] if pop else 0,
    }
