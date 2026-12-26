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
    # False: mở mọi tính năng, không cần đăng nhập (bản chấm ngoại tuyến, script nghiệm thu)
    plans_enforced: bool = True
    # Địa chỉ trang web mà trình duyệt mở được; VNPay đưa người dùng về đây sau khi thanh toán
    public_url: str = "http://localhost:8080"
    # Khóa VNPay sandbox. Thiếu một trong hai thì không mở thanh toán
    vnpay_tmn_code: str = ""
    vnpay_hash_secret: SecretStr | None = None
    wemap_backend_enabled: bool = False
    wemap_backend_budget: int = Field(default=0, ge=0)
    wemap_backend_key: SecretStr | None = None
    wemap_operator_secret: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
