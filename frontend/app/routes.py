"""Trang render phía server (Jinja2), các mảnh HTML cho HTMX và proxy /api/v1.

Frontend không truy cập cơ sở dữ liệu: mọi số liệu lấy từ JSON API của backend
(app/api_client.py), nên trang và /api/v1 luôn khớp nhau.
"""

import json
import logging
import re
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app import ui
from app.account import PRIVATE, Api, can, local_date, local_datetime, viewer_of
from app.api_client import AccessDenied, BackendError
from app.config import Settings, get_settings
from app.projects import PROJECT_ID, login_then

log = logging.getLogger(__name__)

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
templates.env.filters["fmt"] = ui.fmt
templates.env.filters["date"] = local_date
templates.env.filters["datetime"] = local_datetime
templates.env.globals.update(
    local_htmx=(Path(__file__).parent / "static/vendor/htmx.org@2.0.4/htmx.min.js").is_file(),
    can=can,
    asset=ui.asset,
    origin=ui.origin,
    status_label=ui.status_label,
    confidence_tone=ui.confidence_tone,
    CATS=ui.CATS,
    CAT_LABELS=ui.CAT_LABELS,
    INDICATORS=ui.INDICATORS,
    DEFAULT_INDICATOR=ui.DEFAULT_INDICATOR,
    SITE_CATS=ui.SITE_CATS,
    wemap_sdk=ui.wemap_sdk,
    START_GROUPS=ui.START_GROUPS,
    START_BUDGETS=ui.START_BUDGETS,
    DEFAULT_BUDGET=ui.DEFAULT_BUDGET,
    policy_version=ui.POLICY_VERSION,
    issues_url=ui.ISSUES_URL,
    contact_email=lambda: get_settings().contact_email,
)

router = APIRouter(include_in_schema=False)
SettingsDep = Annotated[Settings, Depends(get_settings)]
Html = HTMLResponse


DEFAULT_FALLBACK_STATUS = "Đang dùng bản đồ nội bộ theo yêu cầu (không gọi WeMap)."
FALLBACK_REASONS: dict[str, str] = {
    "401": "WeMap báo lỗi xác thực (401). Đang dùng bản đồ nội bộ.",
    "403": "WeMap từ chối truy cập (403). Kiểm tra quyền và tên miền của khóa. Đang dùng bản đồ nội bộ.",
    "429": "WeMap đã chạm giới hạn truy cập (429). Đang dùng bản đồ nội bộ.",
    "network": "Không kết nối được tới dịch vụ WeMap. Đang dùng bản đồ nội bộ.",
    "sdk": "Không tải hoặc khởi tạo được WeMap SDK. Đang dùng bản đồ nội bộ.",
}


STYLES = ("osm-bright", "osm-liberty", "mapbox-bright")


def offline_ready() -> bool:
    return bool(templates.env.globals["local_htmx"]) and all(
        (Path(__file__).parent / "static/vendor/wemap-gl-js@0.0.4" / name).is_file()
        for name in ("wemap-gl.js", "wemap-gl.css")
    )


def sdk_state(settings: Settings) -> str:
    token = settings.wemap_access_token.strip()
    if not token:
        return "missing"
    if (
        any(x.isspace() for x in token)
        or not token.isprintable()
        or token.startswith(("http://", "https://", "key=", "WEMAP_ACCESS_TOKEN="))
        or token.lower() in {"replace_me", "your_api_key", "changeme"}
    ):
        return "invalid"
    return "configured"


@router.get("/wemap-check", response_class=HTMLResponse)
def wemap_check(request: Request, settings: SettingsDep) -> Html:
    """Local diagnostic. No outbound request, script, or credential in the response."""
    reason = request.query_params.get("reason", "")
    return templates.TemplateResponse(
        request,
        "wemap_check.html",
        {
            "state": sdk_state(settings),
            "origin": str(request.base_url).rstrip("/"),
            "reason": reason if reason in FALLBACK_REASONS else "",
            "styles": STYLES,
        },
        headers={
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'",
            "Referrer-Policy": "no-referrer",
        },
    )


@router.get("/", response_class=HTMLResponse)
def index(request: Request, api: Api, settings: SettingsDep, project: str = "") -> Response:
    opened, project_error = None, ""
    if project:
        try:
            opened = api.project(project) if PROJECT_ID.fullmatch(project) else None
        except AccessDenied:
            return login_then(f"/?project={project}")
        except BackendError:
            log.warning("Không đọc được dự án")
        if not opened or opened["content"]["kind"] != "map":
            opened, project_error = None, "Không mở được dự án này trên bản đồ."
    meta: dict[str, Any] | None = None
    backend_error = None
    try:
        meta = api.meta()
    except BackendError as e:  # backend hoặc cơ sở dữ liệu chưa sẵn sàng: vẫn hiện trang và báo lỗi rõ
        log.warning("Không đọc được dữ liệu tổng quát: %s", e)
        backend_error = str(e).splitlines()[0]
    raw_token = settings.wemap_access_token.strip()
    mode = request.query_params.get("map", "")
    force_local = mode == "local"
    available = offline_ready()
    online = sdk_state(settings) == "configured"
    offline = (
        available
        and not force_local
        and (mode == "offline" or (settings.offline_sdk and (mode != "online" or not online)))
    )
    has_token = (
        online
        and not force_local
        and not offline
        and mode != "offline"
        and (not settings.offline_sdk or mode == "online")
    )
    token = raw_token if has_token else ""
    companies_mode = request.query_params.get("companies")
    local_map_url = (
        f"/?map=local&companies={companies_mode}" if companies_mode in ("all", "off") else "/?map=local"
    )
    reason = request.query_params.get("reason", "")
    layer = request.query_params.get("layer", "")
    if layer in {
        "additional",
        "coverage",
        "outlets",
        "outlet_food",
        "outlet_retail",
        "outlet_business",
        "consensus",
        "proximity",
        "approved",
        "numbered",
        "improved",
        "refinement",
        "business",
        "address",
        "retail",
        "food",
        "access",
        "offices",
        "residential",
        "health",
        "education",
        "sale",
        "rent",
    }:
        params = {"layer": layer}
        for key, pattern in [
            ("market_id", r"[A-Za-z0-9_./-]{1,100}"),
            ("ward", r"[0-9]{5}"),
            ("batch", r"[012]"),
            ("min_score", r"(?:0(?:[.]\d{1,3})?|1(?:[.]0{1,3})?)"),
        ]:
            value = request.query_params.get(key, "")
            if re.fullmatch(pattern, value):
                params[key] = value
        local_map_url += "&" + urlencode(params)
    if opened:
        local_map_url += "&" + urlencode({"project": project})
    style = request.query_params.get("style", "")
    fallback_status = FALLBACK_REASONS.get(reason, DEFAULT_FALLBACK_STATUS) if force_local else None
    app_config = {
        "wemapStyle": style if style in STYLES else STYLES[0],
        "wemapToken": token,
        "offlineSdk": offline,
        "apiBase": "/api/v1",  # proxy của frontend, xem api_proxy()
        "cats": ui.CATS,
        "indicators": ui.INDICATORS,
        "defaultIndicator": ui.DEFAULT_INDICATOR,
        "poiPeriod": ui.poi_period(meta),
        "project": opened["content"] if opened else None,
    }
    headers = {"Cache-Control": "private, no-store"}
    if offline:
        headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; worker-src 'self' blob:; "
            "img-src 'self' data: blob:; connect-src 'self' blob: data:; object-src 'none'"
        )
    return templates.TemplateResponse(
        request,
        "map.html",
        {
            "meta": meta,
            "has_companies": not meta or meta.get("has_companies", True),
            "viewer": viewer_of(api) if meta else None,
            "backend_error": backend_error,
            "has_token": has_token,
            "render_sdk": offline or has_token,
            "offline_sdk": offline,
            "offline_available": available,
            "online_available": online,
            "force_local": force_local,
            "sdk_reason": reason if force_local and reason in FALLBACK_REASONS else "",
            "local_map_url": local_map_url,
            "fallback_status": fallback_status,
            "app_config": app_config,
            "project": opened,
            "error": project_error,
            "weights": meta["weights"] if meta else {},
            "weight_labels": meta["weight_labels"] if meta else {},
            "unused_weights": meta["unused_weights"] if meta else [],
            "weight_short": meta["weight_short_labels"] if meta else {},
        },
        headers=headers,
    )


@router.get("/ui/search", response_class=HTMLResponse)
def ui_search(request: Request, api: Api, q: str = "") -> Html:
    q = q.strip()
    ctx = api.search_places(q, 8) if q else {"query": "", "results": [], "message": None}
    return templates.TemplateResponse(request, "partials/search_results.html", ctx)


@router.get("/ui/start", response_class=HTMLResponse)
def ui_start(request: Request, api: Api, group: str = "office", budget: int = ui.DEFAULT_BUDGET) -> Html:
    """Bước Chọn: nhóm khách và ngân sách một ly dẫn tới vài phường nên xem trước."""
    r = api.start(group, budget, ui.PILOT_WARD)
    ctx = {
        "r": r,
        "error": "" if r else "Lựa chọn không hợp lệ. Chọn lại nhóm khách và ngân sách.",
        "anchor": next((g["anchor"] for g in ui.START_GROUPS if g["id"] == group), ""),
    }
    return templates.TemplateResponse(request, "partials/start.html", ctx)


@router.get("/ui/regions/{geo_code}/profile", response_class=HTMLResponse)
def ui_profile(request: Request, api: Api, geo_code: str, group: str = "") -> Html:
    p = api.profile(geo_code)
    if not p:
        raise HTTPException(404, "Không tìm thấy địa bàn")
    pilot = geo_code == ui.PILOT_WARD
    ctx = {"p": p, "pilot": pilot, "demand": api.demand(geo_code) if pilot else None, "group": group}
    return templates.TemplateResponse(request, "partials/area_profile.html", ctx)


@router.post("/ui/ranking", response_class=HTMLResponse)
def ui_ranking(
    request: Request,
    api: Api,
    size: Annotated[float | None, Form()] = None,
    access: Annotated[float | None, Form()] = None,
    demand: Annotated[float | None, Form()] = None,
    competition: Annotated[float | None, Form()] = None,
    pin: Annotated[list[str] | None, Form()] = None,
    selected: Annotated[str, Form()] = "",
) -> Html:
    # Trọng số không gửi lên thì để backend dùng mặc định
    sent = {"size": size, "access": access, "demand": demand, "competition": competition}
    denied = None
    try:
        out = api.rank({k: v for k, v in sent.items() if v is not None})
    except AccessDenied as e:  # vẫn hiện bảng với trọng số mặc định, kèm lời mời nâng cấp
        denied, out = e.detail, api.rank({})
    max_compare = int(out["max_compare"])
    pins = list(dict.fromkeys(pin or []))
    too_many = len(pins) > max_compare
    pins = pins[:max_compare]
    pinned = [r for r in out["results"] if r["geo_code"] in pins]
    return templates.TemplateResponse(
        request,
        "partials/ranking.html",
        {**out, "pins": pins, "pinned": pinned, "too_many": too_many, "selected": selected, "denied": denied},
    )


@router.post("/ui/survey-count", response_class=HTMLResponse)
def ui_survey_count(request: Request, api: Api, polygon: Annotated[str, Form()]) -> Html:
    invalid = {"error": "Vùng vẽ không hợp lệ: cần ít nhất 3 đỉnh."}
    try:
        geom = json.loads(polygon)
    except json.JSONDecodeError:
        return templates.TemplateResponse(request, "partials/survey_count.html", invalid)
    r = api.survey_count(geom)
    ctx = {"r": r} if r is not None else invalid
    return templates.TemplateResponse(request, "partials/survey_count.html", ctx)


@router.post("/ui/recommendations", response_class=HTMLResponse)
def ui_recommendations(
    request: Request,
    api: Api,
    ward: Annotated[str, Form()] = "",
    category: Annotated[str, Form()] = "cafe",
    radius_m: Annotated[int, Form()] = 400,
    supply: Annotated[str, Form()] = "osm",
) -> Html:
    r, error = None, "Chọn một xã, phường Hà Nội trên bản đồ hoặc trong ô tìm kiếm trước."
    if ward:
        payload = {"ward": ward, "category": category, "radius_m": radius_m}
        if category == "cafe" and supply in ("merged", "strict"):
            payload["supply"] = supply
        r, error = api.analyze("market/recommendations", payload)
    ctx = {"r": r, "error": error, "category": category}
    return templates.TemplateResponse(request, "partials/recommendations.html", ctx)


@router.post("/ui/isochrones", response_class=HTMLResponse)
def ui_isochrones(
    request: Request,
    api: Api,
    lng: Annotated[float | None, Form()] = None,
    lat: Annotated[float | None, Form()] = None,
    mode: Annotated[str, Form()] = "walk",
    direction: Annotated[str, Form()] = "inbound",
    supply: Annotated[str, Form()] = "osm",
) -> Html:
    r, error, zones = None, "Chọn vị trí cửa hàng (A) trước.", None
    if lng is not None and lat is not None:
        payload = {"lng": lng, "lat": lat, "mode": mode, "direction": direction}
        if supply in ("merged", "strict"):
            payload["supply"] = supply
        r, error = api.analyze("market/isochrones", payload)
    if r:
        # Vùng tích lũy: vẽ mốc lớn trước để mốc nhỏ nằm trên
        bands = sorted(r["bands"], key=lambda b: -b["minutes"])
        zones = _collection([(b["geometry"], {"minutes": b["minutes"]}) for b in bands])
    ctx = {"r": r, "error": error, "zones": zones}
    return templates.TemplateResponse(request, "partials/isochrones.html", ctx)


@router.post("/ui/site-checks", response_class=HTMLResponse)
def ui_site_checks(
    request: Request,
    api: Api,
    lng: Annotated[float | None, Form()] = None,
    lat: Annotated[float | None, Form()] = None,
    category: Annotated[str, Form()] = "cafe",
    group: Annotated[str, Form()] = "",
    budget: Annotated[int | None, Form()] = None,
) -> Html:
    """Bước Xác minh: việc cần kiểm tra tại chỗ quanh cửa hàng A."""
    r, error = None, "Chọn vị trí cửa hàng (A) trước."
    if lng is not None and lat is not None:
        payload = {"lng": lng, "lat": lat, "category": category, "group": group or None, "budget": budget}
        r, error = api.analyze("locations/checklist", payload)
    return templates.TemplateResponse(request, "partials/site_checks.html", {"r": r, "error": error})


@router.post("/ui/route", response_class=HTMLResponse)
def ui_route(
    request: Request,
    api: Api,
    origin: Annotated[str, Form()],
    destination: Annotated[str, Form()],
    mode: Annotated[str, Form()] = "walk",
) -> Html:
    """Tuyến đi bộ, xe máy trên mạng OSM nội bộ. Tuyến ô tô do map.js gọi WeMap SDK."""
    r, error, line = None, "Tọa độ điểm đi hoặc điểm đến không hợp lệ.", None
    try:
        payload = {
            "origin": [float(v) for v in origin.split(",")],
            "destination": [float(v) for v in destination.split(",")],
            "mode": mode,
        }
        r, error = api.analyze("wemap/directions", payload)
    except ValueError:
        pass
    if r:
        line = _collection([(r["geometry"], {})])
    return templates.TemplateResponse(request, "partials/route.html", {"r": r, "error": error, "line": line})


def _collection(items: list[tuple[Any, dict[str, Any]]]) -> dict[str, Any]:
    features = [{"type": "Feature", "geometry": g, "properties": p} for g, p in items]
    return {"type": "FeatureCollection", "features": features}


def wemap_online(settings: Settings) -> bool:
    offline = settings.offline_sdk and offline_ready()
    return not offline and sdk_state(settings) == "configured"


@router.get("/projects/{project_id}/report", response_class=HTMLResponse)
def prepare_report(request: Request, api: Api, settings: SettingsDep, project_id: str) -> Response:
    """Trang chụp nền WeMap rồi tải PDF. Không dùng được WeMap thì tải thẳng bản vẽ từ OSM."""
    if not PROJECT_ID.fullmatch(project_id):
        raise HTTPException(404, "Không tìm thấy dự án này.")
    direct = f"/projects/{project_id}/report.pdf"
    if not wemap_online(settings):
        return RedirectResponse(direct, 303, headers=PRIVATE)
    try:
        found = api.report_frame(project_id)
    except AccessDenied:
        return RedirectResponse(direct, 303, headers=PRIVATE)  # đường dẫn đó đưa tới trang đăng nhập hoặc gói
    if not found:
        raise HTTPException(404, "Không tìm thấy dự án này.")
    if not found["frame"]:
        return RedirectResponse(direct, 303, headers=PRIVATE)
    config = {
        **found,
        "pdf": direct,
        "token": settings.wemap_access_token.strip(),
        "style": STYLES[0],
        "sdk": ui.wemap_sdk(False),
    }
    ctx = {"config": config, "viewer": viewer_of(api)}
    return templates.TemplateResponse(request, "project_report.html", ctx, headers=PRIVATE)


@router.get("/studio", response_class=HTMLResponse)
def studio(request: Request, api: Api, settings: SettingsDep, project: str = "") -> Response:
    mode = "offline" if settings.offline_sdk and offline_ready() else "local"
    viewer = viewer_of(api)
    linked = project if PROJECT_ID.fullmatch(project) else ""
    if linked and viewer and not viewer["user"]:
        return login_then(f"/studio?project={linked}")
    offline = mode == "offline"
    online = wemap_online(settings)
    site_map = {
        "mode": mode if offline else "online" if online else "none",
        "token": settings.wemap_access_token.strip() if online else "",
        "style": STYLES[0],
        "sdk": ui.wemap_sdk(offline) if offline or online else None,
    }
    try:
        has_companies = api.meta().get("has_companies", True)
    except BackendError:
        has_companies = True
    ctx = {"map_mode": mode, "viewer": viewer, "project_id": linked, "site_map": site_map}
    ctx["has_companies"] = has_companies
    return templates.TemplateResponse(request, "studio.html", ctx, headers=PRIVATE)


@router.get("/api/v1/{path:path}")
def api_proxy(path: str, request: Request, api: Api) -> Response:
    """map.js lấy GeoJSON qua đây: trình duyệt chỉ nói chuyện với frontend, không cần CORS."""
    if path not in READ_ROUTES and not re.fullmatch(
        r"projects/[0-9a-f-]{36}|regions/[a-zA-Z0-9_-]{1,32}/profile|coffee(?:/(?:[0-9]{5}|grid|report[.]pdf))?",
        path,
    ):
        raise HTTPException(404, "Đường dẫn không được chuyển tiếp.")
    r = api.proxy_get(path, list(request.query_params.multi_items()))
    if r.status_code in (401, 403) and "text/html" in request.headers.get("accept", ""):
        return RedirectResponse("/pricing?feature=export", 303)  # bấm link tải tệp khi chưa có quyền
    headers = {}
    shared = path in PUBLIC_DATA or re.fullmatch(r"coffee/(?:[0-9]{5}|grid)", path)
    if r.status_code == 200 and shared and not NO_DATA.search(r.content[:300]):
        # Giống nhau với mọi người xem: CDN giữ một ngày, triển khai lại là có bản mới. Trình duyệt chỉ nhớ
        # các lớp bản đồ lớn, để dữ liệu vừa nạp lại hiện ngay ở những phần khác.
        keep = 120 if path in {"regions", "pois", "roads"} else 0
        headers["Cache-Control"] = f"public, max-age={keep}, s-maxage=86400"
    return Response(
        r.content, status_code=r.status_code, media_type=r.headers.get("content-type"), headers=headers
    )


# Backend chưa nạp xong dữ liệu: CDN mà giữ câu trả lời này thì trang trống cả ngày dù dữ liệu đã có
NO_DATA = re.compile(rb'"available":\s*false|"features":\s*\[\s*\]')

# Không phụ thuộc người đăng nhập. Không thêm đường dẫn có kiểm tra gói hoặc dữ liệu riêng vào đây
PUBLIC_DATA = frozenset(
    {"regions", "pois", "roads", "expansion", "expansion/summary", "expansion/facets", "coffee"}
)

READ_ROUTES = frozenset(
    {
        "expansion",
        "expansion/summary",
        "expansion/facets",
        "studio/verification",
        "studio/points",
        "meta",
        "pois",
        "projects",
        "roads",
        "regions",
        "regions/coverage",
        "regions/aliases",
        "regions/alley-entrances",
        "search/places",
        "survey/summary",
        "companies",
        "companies/coverage",
        "companies/candidates",
        "companies/map",
        "companies/map/coverage",
        "companies/guides",
        "companies/guides/coverage",
        "companies/references",
        "companies/references/coverage",
        "companies/enrichment",
        "companies/communes",
        "companies/address-context",
        "companies/industries",
        "data/quality",
        "market/gaps",
        "market/insights",
        "market/segments",
        "market/prices",
        "scoring/secondary",
        "scoring/secondary.csv",
        "wemap/queue",
        "wemap/status",
    }
)

ANALYSIS_ROUTES = frozenset(
    {
        "projects",
        "studio/dashboard",
        "studio/sites",
        "studio/report",
        "wemap/directions",
        "wemap/poi",
        "wemap/location",
        "wemap/search",
        "wemap/company",
        "market/recommendations",
        "market/isochrones",
        "locations/analyze",
        "survey/count",
    }
)


@router.post("/api/v1/{path:path}")
def analysis_proxy(path: str, payload: dict[str, Any], api: Api) -> Response:
    """Only pass analytical JSON to fixed internal routes."""
    if path not in ANALYSIS_ROUTES:
        raise HTTPException(404, "Chức năng chưa được mở qua giao diện.")
    if (
        path.startswith("wemap/")
        and payload.get("request_wemap") is not None
        and payload["request_wemap"] is not False
    ):
        raise HTTPException(403, "Giao diện công khai chỉ dùng chế độ ngoại tuyến.")
    try:
        r = api.proxy_post(path, payload)
    except (TypeError, ValueError) as exc:
        raise HTTPException(422, "Dữ liệu JSON không hợp lệ.") from exc
    if path == "studio/report" and r.status_code == 200:
        fmt = "pdf" if payload.get("format") == "pdf" else "xlsx"
        return Response(
            r.content,
            media_type=r.headers.get("content-type"),
            headers={
                "Content-Disposition": f'attachment; filename="vietmarket-hanoi.{fmt}"',
                "Cache-Control": "no-store",
            },
        )
    return Response(r.content, status_code=r.status_code, media_type=r.headers.get("content-type"))
