import math
import re
import secrets
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictFloat

from app.api.v1.endpoints.locations import Location, analyze
from app.core.config import get_settings
from app.db.session import query, query_one
from app.repositories.company_index import DIRECTORY
from app.services import offline_route, wemap_route
from app.services.isochrones import Mode
from app.services.market_area import Category, check_center
from app.services.regions import search_places
from app.services.wemap import gateway
from app.services.wemap_validation import validate_address


async def guard_live(request: Request) -> None:
    """Offline requests stay public. Direct live actions require a separate server-side secret."""
    if request.method != "POST" or not get_settings().wemap_backend_enabled:
        return
    try:
        body = await request.json()
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422, "Yêu cầu cần dùng JSON hợp lệ.") from exc
    if isinstance(body, dict) and body.get("request_wemap") is True:
        secret = get_settings().wemap_operator_secret
        supplied = request.headers.get("X-WeMap-Operator", "")
        if not secret or not secrets.compare_digest(secret.get_secret_value().encode(), supplied.encode()):
            raise HTTPException(403, "Chỉ người vận hành được thực hiện yêu cầu trực tuyến.")


router = APIRouter(prefix="/wemap", tags=["wemap"], dependencies=[Depends(guard_live)])


@router.get("/status")
def status() -> dict[str, Any]:
    """Local budget only. Does not contact WeMap."""
    return gateway().status()


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)
    request_wemap: bool = Field(default=False, strict=True)


class CompanyAction(Action):
    site_id: str = Field(min_length=1, max_length=128)


@router.get("/queue")
def queue(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    rows = query(
        f"""WITH d AS MATERIALIZED ({DIRECTORY}), pending AS (
       SELECT d.address_norm,(array_agg(d.address ORDER BY coalesce(tier IN ('A','B'),false),d.site_id))[1] AS address,
         (array_agg(d.site_id ORDER BY coalesce(tier IN ('A','B'),false),d.site_id))[1] AS site_id,count(*) AS sites,
         count(*) FILTER (WHERE tier='R') AS road_only,
         count(*) FILTER (WHERE tier IS NULL) AS no_evidence,
         count(*) FILTER (WHERE tier IN ('C','I','E','N','Z')) AS weak
       FROM d WHERE review='pending' AND address_norm<>'' AND NOT shadowed
       AND NOT EXISTS (SELECT FROM d v WHERE v.address_norm=d.address_norm AND v.tier='V')
       AND NOT EXISTS (SELECT FROM address_candidates c JOIN d s ON s.site_id=c.site_id
          WHERE s.address_norm=d.address_norm AND c.provider='wemap')
       GROUP BY d.address_norm HAVING bool_or(tier IS NULL OR tier NOT IN ('A','B'))
    ) SELECT site_id,address,sites,road_only,no_evidence,weak,count(*) OVER() AS total_addresses
    FROM pending ORDER BY no_evidence+road_only+weak DESC,road_only DESC,sites DESC,site_id
    LIMIT %s OFFSET %s""",
        (limit + 1, offset),
    )
    return {"results": rows[:limit], "has_more": len(rows) > limit, "calls": 0}


@router.post("/company")
def company(body: CompanyAction) -> dict[str, Any]:
    item = query_one(
        f"""WITH d AS ({DIRECTORY}) SELECT site_id,address,review,shadowed,tier,ward_code,
       method,source,ST_X(point_geom) AS lng,ST_Y(point_geom) AS lat FROM d WHERE site_id=%s""",
        (body.site_id,),
    )
    if item is None:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    item["verified"] = item["tier"] == "V"
    saved = query(
        """WITH chosen AS (SELECT site_id,address_norm FROM company_locations WHERE site_id=%s),
           saved AS (SELECT c.label AS address,ST_X(c.geom) AS lng,ST_Y(c.geom) AS lat,
              bool_or(s.site_id=t.site_id) AS own
           FROM chosen t JOIN company_locations s ON (s.site_id=t.site_id
                 OR (t.address_norm<>'' AND s.address_norm=t.address_norm))
           JOIN address_candidates c ON c.site_id=s.site_id
           WHERE c.provider='wemap' AND s.review='pending'
           GROUP BY c.label,ST_X(c.geom),ST_Y(c.geom))
           SELECT address,lng,lat,'wemap' AS source FROM saved ORDER BY own DESC,address,lng,lat LIMIT 5""",
        (body.site_id,),
    )
    candidates = []
    reason: str | None = "not_requested"
    if item["review"] != "pending" or item["shadowed"] or not item["address"]:
        reason = "not_eligible"
    elif saved:
        candidates = saved
        reason = "saved"
    elif body.request_wemap:
        candidates, reason = gateway().search(item["address"])
    for candidate in candidates:
        candidate["verified"] = False
        candidate["validation"] = check_address(item, candidate)
    priority = {"priority_review": 0, "manual_review": 1, "reject_candidate": 2}
    candidates.sort(key=lambda c: (priority[c["validation"]["review_status"]], -c["validation"]["score"]))
    return {
        "local": item,
        "candidates": candidates,
        "preferred": "wemap"
        if any(c["validation"]["review_status"] == "priority_review" for c in candidates)
        else "local",
        "reason": reason,
        "note": "Đối chiếu địa chỉ đăng ký. Không thay đổi trạng thái duyệt hoặc vị trí đang hiển thị.",
    }


def check_address(item: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    matches = query(
        """SELECT geo_code FROM admin_units WHERE parent_code='01' AND level='xa_phuong'
        AND geography_version='VN-2025' AND ST_Covers(geom,ST_SetSRID(ST_Point(%s,%s),4326))
        ORDER BY geo_code""",
        (candidate["lng"], candidate["lat"]),
    )
    wards = [r["geo_code"] for r in matches]
    expected = item["ward_code"]
    inside = len(wards) == 1 and (not expected or expected in wards)
    result = validate_address(item["address"], candidate, inside)
    result.update(candidate_wards=wards, expected_ward=expected)
    if not expected and inside:
        result["inside_ward"] = None
        result["matches"]["inside_ward"] = None
        result["score"] = max(0, result["score"] - 30)
        result["reasons"] = [r for r in result["reasons"] if r != "exact_address_inside_ward"] + [
            "unknown_ward"
        ]
        if result["review_status"] == "priority_review":
            result["review_status"] = "manual_review"
    return result


class SearchAction(Action):
    q: str = Field(min_length=1, max_length=250)
    kind: Literal["region", "company", "poi", "road", "all"] = "all"
    limit: int = Field(default=8, ge=1, le=50, strict=True)
    extended: bool = False


@router.post("/search")
def search(body: SearchAction) -> dict[str, Any]:
    text = " ".join(body.q.split())
    local = search_places(text, body.limit, body.kind, body.extended)["results"]
    # Avoid sending administrative, company and tax identifiers to a geocoder.
    identifier = re.fullmatch(r"(?:[0-9 -]+|(?:HN|KCN|HHTIP)-[\w-]+)", text, re.I)
    exact = any(str(row["id"]).casefold() == text.casefold() for row in local)
    places: list[dict[str, Any]] = []
    reason: str | None = "not_requested"
    if identifier or exact or body.kind == "region":
        reason = "local_identifier"
    elif body.request_wemap:
        places, reason = gateway().search(text)
    return {
        "query": text,
        "wemap": places,
        "local": local,
        "preferred": "wemap" if places else "local",
        "reason": reason,
        "note": "Giữ mã hồ sơ từ danh bạ. Địa điểm WeMap chưa chứng minh danh tính pháp nhân.",
    }


class RouteAction(Action):
    origin: tuple[StrictFloat, StrictFloat]
    destination: tuple[StrictFloat, StrictFloat]
    mode: Mode = "walk"


@router.post("/directions")
def directions(body: RouteAction) -> dict[str, Any]:
    if not all(105.28 <= x <= 106.08 and 20.56 <= y <= 21.39 for x, y in (body.origin, body.destination)):
        raise HTTPException(422, "Tọa độ ngoài phạm vi Hà Nội")
    check_center(*body.origin)
    check_center(*body.destination)
    if body.origin == body.destination:
        raise HTTPException(422, "Điểm đi và điểm đến trùng nhau.")
    reason: str | None = "not_requested"
    if body.request_wemap:
        result, reason = wemap_route.directions(gateway(), body.origin, body.destination, body.mode)
        if result is not None:
            return result
    try:
        local = offline_route.route(body.origin, body.destination, body.mode)
    except HTTPException as exc:
        raise HTTPException(
            exc.status_code,
            detail={"message": exc.detail, "fallback_reason": reason, "route_available": False},
        ) from exc
    return {**local, "fallback_reason": reason}


class PoiAction(Action):
    center: tuple[StrictFloat, StrictFloat]
    q: str = Field(min_length=2, max_length=120)
    category: Category | None = None
    radius_m: int = Field(default=800, ge=50, le=3000, strict=True)


@router.post("/poi")
def poi(body: PoiAction) -> dict[str, Any]:
    """A named lookup, never bulk ingestion, and no automatic merging."""
    if not (105.28 <= body.center[0] <= 106.08 and 20.56 <= body.center[1] <= 21.39):
        raise HTTPException(422, "Tọa độ ngoài phạm vi Hà Nội")
    check_center(*body.center)
    local = query(
        """WITH center AS (SELECT ST_SetSRID(ST_Point(%s,%s),4326) AS g)
      SELECT p.id,p.name,p.category,p.source_id,ST_X(p.geom) AS lng,ST_Y(p.geom) AS lat,
        round(ST_Distance(p.geom::geography,g::geography)) AS distance_m
      FROM pois p,center WHERE p.geom && ST_Expand(g,0.04)
        AND ST_DWithin(p.geom::geography,g::geography,%s)
        AND (%s::text IS NULL OR p.category=%s)
        AND strpos(unaccent(lower(p.name)),unaccent(lower(%s)))>0
      ORDER BY distance_m,p.id LIMIT 50""",
        (*body.center, body.radius_m, body.category, body.category, body.q),
    )
    external = []
    reason: str | None = "not_requested"
    if body.request_wemap:
        places, reason = gateway().search(body.q)
        for place in places:
            row = query_one(
                """SELECT ST_Distance(ST_SetSRID(ST_Point(%s,%s),4326)::geography,
                         ST_SetSRID(ST_Point(%s,%s),4326)::geography) AS meters""",
                (*body.center, place["lng"], place["lat"]),
            )
            if row and row["meters"] <= body.radius_m:
                external.append(
                    {**place, "distance_m": round(row["meters"]), "category": None, "verified": False}
                )
    return {
        "wemap": sorted(external, key=lambda p: p["distance_m"]),
        "local": local,
        "preferred": "wemap" if external else "local",
        "reason": reason,
        "note": "Lọc kết quả tìm theo tên trong bán kính. Bộ lọc ngành chỉ áp dụng cho POI nội bộ. Không cộng hai nguồn.",
    }


class LocationAction(RouteAction):
    target_minutes: int = Field(default=10, ge=1, le=120, strict=True)


@router.post("/location")
def location(body: LocationAction) -> dict[str, Any]:
    """Analyse one inbound trip alongside the destination's 400/800 metre rings."""
    trip = directions(body)
    site = analyze(Location(lng=body.destination[0], lat=body.destination[1]))
    straight = math.dist(
        (body.origin[0] * 103960, body.origin[1] * 110720),
        (body.destination[0] * 103960, body.destination[1] * 110720),
    )
    return {
        "destination_analysis": site,
        "trip": trip,
        "straight_m": round(straight, 1),
        "detour_ratio": round(trip["distance_m"] / straight, 2) if straight >= 10 else None,
        "target_minutes": body.target_minutes,
        "within_target": trip["duration_s"] <= body.target_minutes * 60,
        "note": "Một hành trình từ điểm hút khách tới vị trí đề xuất. Vòng 400/800 m tính theo bán kính, không phải vùng thời gian.",
    }
