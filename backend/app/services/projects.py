"""Lưu, mở lại, sửa và xóa dự án của người đang đăng nhập."""

from typing import Any
from uuid import UUID

from fastapi import HTTPException

from app.core.config import get_settings
from app.db.session import Row
from app.repositories import projects as repo
from app.schemas.project import ProjectIn, ProjectPatch
from app.services import plans


def _user(token: str) -> Row:
    return plans.signed_in(token, plans.PROJECTS, "Cần đăng nhập để lưu và mở dự án.")


def _found(row: Row | None) -> Row:
    # Dự án của người khác trả lời giống dự án không tồn tại
    if not row:
        raise HTTPException(404, "Không tìm thấy dự án này.")
    return row


def _limit(user_id: int) -> tuple[plans.Plan, int | None]:
    plan = plans.PLANS[plans.current_plan(user_id)[0]]
    return plan, plan.max_projects if get_settings().plans_enforced else None


def listing(token: str) -> dict[str, Any]:
    user = _user(token)
    return {"limit": _limit(user["id"])[1], "items": repo.of_user(user["id"])}


def get(token: str, project_id: UUID) -> Row:
    return _found(repo.find(_user(token)["id"], project_id))


def create(token: str, body: ProjectIn) -> Row:
    user = _user(token)
    plan, limit = _limit(user["id"])
    row = repo.create(user["id"], body.name, body.content.model_dump(mode="json"), limit)
    if not row:
        message = f"Gói {plan.name} lưu được {limit} dự án. Xóa bớt dự án cũ, hoặc dùng gói Pro để lưu không giới hạn."
        raise plans.denied(403, "quota_exceeded", plans.PROJECTS, message)
    return row


def update(token: str, project_id: UUID, body: ProjectPatch) -> Row:
    """Hết hạn Pro vẫn mở, sửa, xóa được dự án đã có; chỉ không tạo thêm được."""
    content = body.content.model_dump(mode="json") if body.content else None
    return _found(repo.update(_user(token)["id"], project_id, body.name, content))


def delete(token: str, project_id: UUID) -> None:
    if not repo.delete(_user(token)["id"], project_id):
        _found(None)
