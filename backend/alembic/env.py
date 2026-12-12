"""Alembic chạy migration viết tay (SQL PostGIS) trên DATABASE_URL.

Không dùng autogenerate: schema có view, materialized view và chỉ mục không gian mà
autogenerate không so sánh đúng. Mỗi thay đổi schema là một file trong alembic/versions/.
"""

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import get_settings

config = context.config


def database_url() -> str:
    url = config.get_main_option("sqlalchemy.url") or get_settings().database_url
    # SQLAlchemy cần chỉ rõ driver psycopg 3
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def run_migrations_offline() -> None:
    context.configure(url=database_url(), literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
