"""Cấu hình đọc từ biến môi trường (hoặc tệp .env khi chạy ngoài Docker)."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # .env ở gốc repo (chạy từ backend/) hoặc ngay thư mục hiện tại.
    # env_ignore_empty: dòng "DATABASE_URL=" để trống trong .env thì dùng giá trị mặc định
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore", env_ignore_empty=True)

    database_url: str = "postgresql://vmm:vmm@localhost:5433/vmm"
    log_level: str = "INFO"
    db_pool_max: int = 5
    wemap_backend_enabled: bool = False
    wemap_backend_budget: int = Field(default=0, ge=0)
    wemap_backend_key: SecretStr | None = None
    wemap_operator_secret: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
