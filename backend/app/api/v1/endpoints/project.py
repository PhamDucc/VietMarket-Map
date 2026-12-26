from typing import Any
from uuid import UUID

from fastapi import APIRouter

from app.schemas.project import ProjectIn, ProjectList, ProjectOut, ProjectPatch
from app.services import projects
from app.services.plans import Token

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


@router.patch("/{project_id}", response_model=ProjectOut)
def update(project_id: UUID, body: ProjectPatch, token: Token) -> dict[str, Any]:
    return projects.update(token, project_id, body)


@router.delete("/{project_id}", status_code=204)
def delete(project_id: UUID, token: Token) -> None:
    projects.delete(token, project_id)
