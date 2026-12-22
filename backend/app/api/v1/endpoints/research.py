"""Secondary research only. Anchor counts are not counts of people."""

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query

from app.db.session import query_one
from app.services.competition import compare_supply
from app.services.demand_evidence import demand_evidence
from app.services.market_area import WARD_SQL
from app.services.market_gaps import market_gaps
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
        SELECT p.id,p.category,nullif(btrim(p.name),'') AS title FROM wards w JOIN pois p ON ST_Contains(w.geom,p.geom)
        WHERE w.geo_code=%s AND p.source_id='osm_pois'
        AND NOT EXISTS (SELECT FROM wards o WHERE o.geo_code<>w.geo_code AND ST_Contains(o.geom,p.geom))
    ), grouped AS (SELECT category,count(*) AS n FROM points GROUP BY category),
    labels AS (SELECT min(title) AS label,count(*) AS listings FROM points
        WHERE category='cafe' AND title IS NOT NULL GROUP BY lower(title)
        ORDER BY listings DESC,label LIMIT 10)
    SELECT name, population,(SELECT jsonb_object_agg(category,n) FROM grouped) AS counts,
        (SELECT count(title) FROM points WHERE category='cafe') AS named_cafes,
        (SELECT jsonb_agg(labels ORDER BY listings DESC,label) FROM labels) AS cafe_labels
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
        "named_cafes": row["named_cafes"],
        "cafe_labels": row["cafe_labels"] or [],
        "segments": groups,
        "sources": ["osm_pois", "hn_plan 2025"],
        "note": "Điểm hút khách chỉ gợi ý nhóm có thể hiện diện. Các nhóm có thể chồng nhau. Chưa đo số khách hay tỷ lệ mua.",
    }


@router.get("/prices")
def get_prices(budget_vnd: Annotated[int | None, Query(ge=0, le=10000000)] = None) -> dict[str, Any]:
    return prices(budget_vnd)


NEEDS = {
    "education": (
        "Đồ uống vừa ngân sách, có chỗ ngồi",
        "Đối chiếu giá cùng dung tích, Wi-Fi và chỗ ngồi trên thực đơn, trang cửa hàng.",
    ),
    "office": ("Mua nhanh trước giờ làm", "Đối chiếu giờ mở cửa và lựa chọn đặt trước."),
    "transit": ("Mang đi thuận đường", "Kiểm tra đường đi bộ tới điểm đón và dịch vụ mang đi."),
    "market": ("Điểm dừng gần nơi mua sắm", "Đối chiếu lối vào chợ, giờ phục vụ và khoảng cách đi bộ."),
}


@router.get("/insights")
def insights(ward: Ward) -> dict[str, Any]:
    base = segments(ward)
    markets = market_gaps("cafe")["results"]
    gap = next((r for r in markets if r["geo_code"] == ward), None)
    if gap is None:
        raise HTTPException(404, "Địa bàn không còn trong tập so sánh")
    ideas = []
    for group in base["segments"]:
        if not group["anchors"]:
            continue
        need, check = NEEDS[group["segment"]]
        ideas.append(
            {
                "segment": group["segment"],
                "anchors": group["anchors"],
                "hypothesis": need,
                "next_evidence": check,
                "measured_preference": None,
            }
        )
    interpretation = "insufficient"
    if gap["confidence"] == "observed" and gap["gap"] is not None:
        interpretation = "below_benchmark" if gap["gap"] > 0 else "at_or_above_benchmark"
    return {
        "observations": base,
        "demand_evidence": demand_evidence(base),
        "cafe_supply": gap,
        "competition": compare_supply(gap, markets),
        "supply_status": interpretation,
        "hypotheses": ideas,
        "service_gap_confirmed": None,
        "limitations": [
            "Chênh lệch POI theo dân số chưa xác nhận nhu cầu chưa được phục vụ.",
            "Chưa có doanh số, lưu lượng khách hoặc giá tại từng cửa hàng.",
        ],
        "sources": base["sources"],
    }
