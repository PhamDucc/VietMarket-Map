"""Compare concentric catchments using distances in metres."""

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db.session import query
from app.services.site_checks import checklist
from app.services.survey import count_in_polygon
from pipelines.customer_choices import Segment

router = APIRouter(prefix="/locations", tags=["locations"])


class Location(BaseModel):
    lng: float = Field(ge=-180, le=180, allow_inf_nan=False, strict=True)
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False, strict=True)


class CheckedLocation(Location):
    category: Literal["cafe", "food", "retail", "finance", "health"] = "cafe"
    group: Segment | None = None  # nhóm khách và ngân sách một ly ở bước Chọn, chỉ dùng cho cà phê
    budget: int | None = Field(default=None, ge=15000, le=100000)


@router.post("/checklist")
def site_checklist(body: CheckedLocation) -> dict[str, Any]:
    """Bước Xác minh: những điều cần kiểm tra tại chỗ quanh một điểm."""
    result = checklist(body.lng, body.lat, body.category, body.group, body.budget)
    if result is None:
        raise HTTPException(422, "Điểm nằm ngoài địa bàn đã nạp.")
    return result


@router.post("/analyze")
def analyze(body: Location) -> dict[str, Any]:
    rings = query(
        """
      WITH c AS (SELECT ST_SetSRID(ST_MakePoint(%s,%s),4326) pt),
      zones AS (
        SELECT pt,r,ST_Buffer(pt::geography,r,48)::geometry g
        FROM c CROSS JOIN (VALUES (400),(800)) AS radii(r)
        WHERE EXISTS (SELECT 1 FROM admin_units a WHERE (a.level='xa_phuong' OR (a.level='demo' AND NOT EXISTS (SELECT 1 FROM admin_units real_ward WHERE real_ward.level='xa_phuong'))) AND ST_Covers(a.geom,pt)))
      SELECT r AS radius_m, ST_AsGeoJSON(g)::json AS geometry,
        (SELECT count(*) FROM company_locations s WHERE s.review='verified' AND s.geom && ST_Expand(g,0.0001)
          AND ST_DWithin(s.geom::geography,pt::geography,r)) AS verified_sites,
        (SELECT sum(ST_Length(ST_CollectionExtract(ST_Intersection(t.geom,g),2)::geography))::float8
          FROM road_segments t WHERE ST_Intersects(t.geom,g)) AS road_length_m,
        (SELECT min(ST_Distance(p.geom::geography,pt::geography)) FROM pois p
          WHERE p.category='cafe' AND p.geom && ST_Expand(g,0.0001)
          AND ST_DWithin(p.geom::geography,pt::geography,r)) AS nearest_cafe_m,
        (SELECT jsonb_object_agg(category,n) FROM (
           SELECT p.category,count(*) n FROM pois p WHERE p.geom && ST_Expand(g,0.0001)
           AND ST_DWithin(p.geom::geography,pt::geography,r) GROUP BY p.category) x) AS points
      FROM zones ORDER BY r""",
        (body.lng, body.lat),
    )
    if not rings:
        raise HTTPException(422, "Tâm nằm ngoài địa bàn đã nạp.")
    for ring in rings:
        metrics = count_in_polygon(ring["geometry"])
        points = ring.pop("points") or {}
        metrics["counts"] = {k: points.get(k, 0) for k in set(metrics["counts"]) | set(points)}
        ring.update(metrics)
    return {
        "center": [body.lng, body.lat],
        "rings": rings,
        "note": "Hai vùng tính từ cùng tâm theo khoảng cách thẳng. Số đếm chỉ phản ánh dữ liệu đã nạp. Không cộng hai vùng.",
    }
