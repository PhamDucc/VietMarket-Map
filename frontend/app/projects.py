"""Dự án đã lưu: ô lưu trên trang bản đồ, trang danh sách, và JSON cho studio.js."""

import json
import re
from typing import Annotated, Any
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Body, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.account import PRIVATE, Api, page
from app.api_client import AccessDenied, BackendClient

router = APIRouter(include_in_schema=False)
PROJECT_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
SITE_NOTE = {"sites": "So sánh mặt bằng", "grid": "Ô lưới Cầu Giấy", "map": "Bản đồ"}


def login_then(url: str) -> Response:
    return RedirectResponse("/login?next=" + quote(url, safe="/"), 303, headers=PRIVATE)


def open_url(project: dict[str, Any]) -> str:
    return f"{'/' if project['content']['kind'] == 'map' else '/studio'}?project={project['id']}"


def describe(content: dict[str, Any]) -> str:
    """Một dòng tóm tắt để phân biệt các dự án trong danh sách."""
    parts = [SITE_NOTE[content["kind"]]]
    if content["kind"] == "map":
        if content["ward"]:
            parts.append(content["ward_name"] or content["ward"])
        points = [name for name, key in (("A", "a"), ("B", "b")) if content[key]]
        if points:
            parts.append("điểm " + ", ".join(points))
        if content["pins"]:
            parts.append(f"so sánh {len(content['pins'])} địa bàn")
    elif content["kind"] == "sites":
        parts.append(
            f"{len(content['comparison']['sites'])} địa điểm, bán kính {content['comparison']['radius']} m"
        )
    else:
        parts.append(content["cell"])
    return " · ".join(parts)


@router.get("/projects", response_class=HTMLResponse)
def listing(request: Request, api: Api) -> Response:
    return _listing(request, api)


def _listing(request: Request, api: BackendClient, error: str = "") -> Response:
    try:
        found = api.projects()
        viewer = api.access()
    except AccessDenied:
        return login_then("/projects")
    rows = [{**p, "url": open_url(p), "about": describe(p["content"])} for p in found["items"]]
    ctx = {"projects": rows, "limit": found["limit"], "viewer": viewer, "error": error}
    return page(request, "projects.html", ctx, 400 if error else 200)


@router.get("/projects/{project_id}/report.pdf")
def report(api: Api, project_id: str) -> Response:
    """Tệp PDF của dự án; backend kiểm tra chủ dự án và gói."""
    if not PROJECT_ID.fullmatch(project_id):
        raise HTTPException(404, "Không tìm thấy dự án này.")
    r = api.proxy_get(f"projects/{project_id}/report.pdf", [])
    if r.status_code == 401:
        return login_then("/projects")
    if r.status_code == 403:
        return RedirectResponse("/pricing?feature=export", 303, headers=PRIVATE)
    if r.status_code != 200:
        missing = r.status_code == 404
        raise HTTPException(
            404 if missing else 502,
            "Không tìm thấy dự án này." if missing else "Chưa tạo được báo cáo. Thử lại sau.",
        )
    return _pdf(r)


def _pdf(r: httpx.Response) -> Response:
    headers = {**PRIVATE, "Content-Disposition": r.headers.get("content-disposition", "attachment")}
    return Response(r.content, media_type="application/pdf", headers=headers)


@router.post("/projects/{project_id}/report.pdf")
def report_with_map(
    api: Api, project_id: str, saved: str, image: Annotated[bytes, Body(media_type="image/jpeg")]
) -> Response:
    """Trang chuẩn bị báo cáo gửi ảnh nền WeMap tới đây. Không nhận được thì trang đó tải bản vẽ từ OSM."""
    if not PROJECT_ID.fullmatch(project_id):
        raise HTTPException(404, "Không tìm thấy dự án này.")
    try:
        r = api.report_with_map(project_id, saved, image)
    except AccessDenied as e:
        raise HTTPException(403, e.detail["message"]) from e
    if r.status_code != 200:
        raise HTTPException(r.status_code, "Không ghép được ảnh nền vào báo cáo.")
    return _pdf(r)


@router.post("/projects/{project_id}/rename", response_class=HTMLResponse)
def rename(request: Request, api: Api, project_id: str, name: Annotated[str, Form()] = "") -> Response:
    return _change(request, api, project_id, lambda: api.save_project(name, None, project_id)[1])


@router.post("/projects/{project_id}/delete", response_class=HTMLResponse)
def delete(request: Request, api: Api, project_id: str) -> Response:
    def remove() -> str:
        api.delete_project(project_id)  # đã bị xóa ở tab khác thì danh sách mới cũng không còn
        return ""

    return _change(request, api, project_id, remove)


def _change(request: Request, api: BackendClient, project_id: str, action: Any) -> Response:
    if not PROJECT_ID.fullmatch(project_id):
        raise HTTPException(404, "Không tìm thấy dự án này.")
    try:
        error = action()
    except AccessDenied:
        return login_then("/projects")
    return _listing(request, api, error) if error else RedirectResponse("/projects", 303, headers=PRIVATE)


@router.post("/ui/projects", response_class=HTMLResponse)
def save_from_map(
    request: Request,
    api: Api,
    name: Annotated[str, Form()] = "",
    content: Annotated[str, Form()] = "",
    project_id: Annotated[str, Form()] = "",
    as_new: Annotated[bool, Form()] = False,
) -> Response:
    """Mảnh HTMX dưới ô tên dự án. map.js gửi trạng thái bản đồ trong content."""
    current = project_id if PROJECT_ID.fullmatch(project_id) else ""
    ctx: dict[str, Any] = {"project": {"id": current, "name": name} if current else None}
    try:
        project, ctx["error"] = api.save_project(name, json.loads(content), "" if as_new else current)
        if project:
            ctx |= {"project": project, "saved": True}
    except json.JSONDecodeError:
        ctx["error"] = "Trạng thái bản đồ không hợp lệ. Tải lại trang rồi thử lại."
    except AccessDenied as e:
        ctx["denied"] = e.detail
    return page(request, "partials/project_state.html", ctx)


@router.delete("/api/v1/projects/{project_id}")
def delete_json(api: Api, project_id: str) -> Response:
    if not PROJECT_ID.fullmatch(project_id) or not api.delete_project(project_id):
        raise HTTPException(404, "Không tìm thấy dự án này.")
    return Response(status_code=204)
