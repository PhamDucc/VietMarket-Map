"""Kết nối PostgreSQL/PostGIS bằng pool của psycopg.

Truy vấn không gian viết bằng SQL thuần trong app/repositories; schema chỉ đổi qua Alembic.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.core.config import get_settings

_pool: ConnectionPool | None = None

Row = dict[str, Any]


def open_pool(url: str | None = None) -> None:
    global _pool
    if _pool is not None:
        return
    s = get_settings()
    _pool = ConnectionPool(
        url or s.database_url,
        min_size=1,
        max_size=s.db_pool_max,
        kwargs={"row_factory": dict_row},
        open=False,
    )
    _pool.open(wait=True, timeout=30)


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def _get_pool() -> ConnectionPool:
    if _pool is None:
        open_pool()
    assert _pool is not None
    return _pool


@contextmanager
def transaction() -> Iterator[Connection[Row]]:
    """Nhiều câu lệnh cùng thành công hoặc cùng hủy."""
    with _get_pool().connection() as conn:
        yield conn  # type: ignore[misc]


def query(sql: str, params: Any = None) -> list[Row]:
    with _get_pool().connection() as conn:
        return conn.execute(sql, params).fetchall()  # type: ignore[return-value]


def query_one(sql: str, params: Any = None) -> Row | None:
    with _get_pool().connection() as conn:
        return conn.execute(sql, params).fetchone()  # type: ignore[return-value]
