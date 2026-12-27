"""Cấu hình frontend, đọc từ biến môi trường (hoặc tệp .env khi chạy ngoài Docker)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # .env ở gốc repo (chạy từ frontend/) hoặc ngay thư mục hiện tại.
    # env_ignore_empty: dòng "BACKEND_URL=" để trống trong .env thì dùng giá trị mặc định
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore", env_ignore_empty=True)

    # Địa chỉ backend mà server frontend gọi tới (trong Docker: http://backend:8000).
    # Trình duyệt không gọi thẳng backend: map.js gọi /api/v1/* của frontend, frontend chuyển tiếp.
    backend_url: str = "http://localhost:8000"
    backend_timeout: float = 30.0
    # Token WeMap được chèn vào trang qua window.APP_CONFIG. Token chạy trong trình duyệt nên
    # không giấu được hoàn toàn: phải giới hạn theo tên miền ở phía WeMap.
    wemap_access_token: str = ""
    # Header chứa địa chỉ thật của người dùng khi chạy sau proxy, ví dụ x-real-ip. Để trống khi không có
    # proxy, vì người dùng tự đặt được header này.
    client_ip_header: str = ""
    # Email của nhóm hiện ở chân trang và trang chính sách. Để trống thì chỉ hiện trang góp ý trên GitHub
    contact_email: str = ""
    offline_sdk: bool = False
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
