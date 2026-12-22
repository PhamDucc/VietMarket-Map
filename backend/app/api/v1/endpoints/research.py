"""Secondary research only. Anchor counts are not counts of people."""

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query

from app.db.session import query_one
from app.services.market_area import WARD_SQL
from app.services.menu import prices

router = APIRouter(prefix="/market", tags=["market"])
Ward = Annotated[str, Query(pattern="^[0-9]{5}$")]
GROUPS = {
    "education": "Người học",
    "office": "Người làm văn phòng",
    "transit": "Người đi lại",
    "market": "Người mua sắm",
}


@router.get("/segments")
def segments(ward: Ward) -> dict[str, Any]:
    row = query_one(
        f"""WITH wards AS ({WARD_SQL}),
    points AS (
        SELECT p.id,p.category FROM wards w JOIN pois p ON ST_Contains(w.geom,p.geom)
        WHERE w.geo_code=%s AND p.source_id='osm_pois'
        AND NOT EXISTS (SELECT FROM wards o WHERE o.geo_code<>w.geo_code AND ST_Contains(o.geom,p.geom))
    ), grouped AS (SELECT category,count(*) AS n FROM points GROUP BY category)
    SELECT name, population,(SELECT jsonb_object_agg(category,n) FROM grouped) AS counts
    FROM wards WHERE geo_code=%s""",
        (ward, ward),
    )
    if row is None:
        raise HTTPException(404, "Không tìm thấy địa bàn Hà Nội")
    pop = row["population"]
    counts = row["counts"] or {}
    groups = []
    for key, label in GROUPS.items():
        anchors = counts.get(key, 0)
        groups.append(
            {
                "segment": key,
                "hypothesis": label,
                "anchors": anchors,
                "per_10k_residents": round(anchors * 10000 / pop, 2) if pop and pop > 0 and counts else None,
                "evidence": "observed" if anchors else "not_observed",
            }
        )
    return {
        "ward": ward,
        "name": row["name"],
        "population": pop,
        "observed_pois": sum(counts.values()),
        "observed_cafes": counts.get("cafe", 0),
        "segments": groups,
        "sources": ["osm_pois", "hn_plan 2025"],
        "note": "Điểm hút khách chỉ gợi ý nhóm có thể hiện diện. Các nhóm có thể chồng nhau. Chưa đo số khách hay tỷ lệ mua.",
    }


@router.get("/prices")
def get_prices(budget_vnd: Annotated[int | None, Query(ge=0, le=10000000)] = None) -> dict[str, Any]:
    return prices(budget_vnd)
