import re
from datetime import datetime
from typing import Annotated, Any
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Response

from app.schemas.project import ProjectIn, ProjectList, ProjectOut, ProjectPatch
from app.services import project_report, projects
from app.services.plans import Token, require

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=ProjectList)
def listing(token: Token) -> dict[str, Any]:
    return projects.listing(token)


@router.post("", response_model=ProjectOut, status_code=201)
def create(body: ProjectIn, token: Token) -> dict[str, Any]:
    return projects.create(token, body)


@router.get("/{project_id}", response_model=ProjectOut)
def detail(project_id: UUID, token: Token) -> dict[str, Any]:
    return projects.get(token, project_id)


@router.get("/{project_id}/report.pdf", dependencies=[Depends(require("export"))])
def report(project_id: UUID, token: Token) -> Response:
    """Báo cáo của dự án, tính lại trên dữ liệu hiện tại; bản đồ vẽ từ dữ liệu OSM."""
    return _file(projects.get(token, project_id))


@router.get("/{project_id}/report/frame", dependencies=[Depends(require("export"))])
def report_frame(project_id: UUID, token: Token) -> dict[str, Any]:
    """Khung bản đồ của báo cáo, để trình duyệt chụp nền WeMap đúng chỗ."""
    project = projects.get(token, project_id)
    return {
        "name": project["name"],
        "updated_at": project["updated_at"],
        "frame": project_report.frame(project),
    }


@router.post("/{project_id}/report.pdf", dependencies=[Depends(require("export"))])
def report_with_map(
    project_id: UUID,
    token: Token,
    saved: datetime,
    image: Annotated[bytes, Body(media_type="image/jpeg")],
) -> Response:
    """Báo cáo có ảnh nền WeMap do trình duyệt chụp. Ảnh không được lưu lại."""
    project = projects.get(token, project_id)
    if project["updated_at"] != saved:  # dự án đổi sau khi chụp: ảnh có thể sai khung
        raise HTTPException(409, "Dự án vừa thay đổi. Tải lại báo cáo.")
    return _file(project, image)


def _file(project: dict[str, Any], image: bytes | None = None) -> Response:
    name = quote(re.sub(r'[\\/:*?"<>|]', "-", project["name"]), safe="")
    return Response(
        project_report.pdf(project, image),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=\"vietmarket-du-an.pdf\"; filename*=UTF-8''{name}.pdf",
            "Cache-Control": "private, no-store",
        },
    )


@router.patch("/{project_id}", response_model=ProjectOut)
def update(project_id: UUID, body: ProjectPatch, token: Token) -> dict[str, Any]:
    return projects.update(token, project_id, body)


@router.delete("/{project_id}", status_code=204)
def delete(project_id: UUID, token: Token) -> None:
    projects.delete(token, project_id)
