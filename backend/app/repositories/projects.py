"""SQL cho dự án đã lưu. Mọi câu đều lọc theo user_id: không có đường đọc dự án của người khác."""

from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from app.db.session import Row, query, query_one, transaction

COLUMNS = "id, name, content, created_at, updated_at"


def of_user(user_id: int) -> list[Row]:
    return query(f"SELECT {COLUMNS} FROM projects WHERE user_id=%s ORDER BY updated_at DESC, id", (user_id,))


def find(user_id: int, project_id: UUID) -> Row | None:
    return query_one(f"SELECT {COLUMNS} FROM projects WHERE user_id=%s AND id=%s", (user_id, project_id))


def create(user_id: int, name: str, content: dict[str, Any], limit: int | None) -> Row | None:
    """None nếu đã đủ số dự án của gói. Khóa dòng người dùng để hai lần lưu song song không vượt giới hạn."""
    with transaction() as conn:
        conn.execute("SELECT 1 FROM users WHERE id=%s FOR UPDATE", (user_id,))
        return conn.execute(
            f"""INSERT INTO projects(user_id, name, content) SELECT %(user)s, %(name)s, %(content)s
                WHERE %(limit)s::int IS NULL
                   OR (SELECT count(*) FROM projects WHERE user_id=%(user)s) < %(limit)s
                RETURNING {COLUMNS}""",
            {"user": user_id, "name": name, "content": Jsonb(content), "limit": limit},
        ).fetchone()


def update(user_id: int, project_id: UUID, name: str | None, content: dict[str, Any] | None) -> Row | None:
    return query_one(
        f"""UPDATE projects SET name=coalesce(%s, name), content=coalesce(%s::jsonb, content), updated_at=now()
            WHERE user_id=%s AND id=%s RETURNING {COLUMNS}""",
        (name, Jsonb(content) if content else None, user_id, project_id),
    )


def delete(user_id: int, project_id: UUID) -> bool:
    return (
        query_one("DELETE FROM projects WHERE user_id=%s AND id=%s RETURNING id", (user_id, project_id))
        is not None
    )
