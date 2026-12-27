"""Fixture dùng chung.

Test cần cơ sở dữ liệu đọc TEST_DATABASE_URL (một database PostGIS RIÊNG cho test, vì dữ liệu
trong đó bị xóa mỗi lần chạy). Không đặt biến này thì các test đó được bỏ qua.
  make test                      # trong Docker, tự tạo database vmm_test
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings

TEST_DB = os.getenv("TEST_DATABASE_URL")
# Khóa thật trong .env của máy không được lọt vào test
Settings.model_config["env_file"] = None

# Cấu hình ứng dụng phải trỏ vào database test trước khi app được import.
if TEST_DB:
    os.environ["DATABASE_URL"] = TEST_DB


@pytest.fixture(scope="session")
def db_url() -> str:
    if not TEST_DB:
        pytest.skip("Chưa đặt TEST_DATABASE_URL (database PostGIS dành riêng cho test)")
    from tests.seed import reset

    reset(TEST_DB)
    return TEST_DB


@pytest.fixture(scope="session")
def client(db_url: str) -> Iterator[TestClient]:
    from app.core.config import get_settings
    from app.main import app

    get_settings.cache_clear()
    with TestClient(app) as c:
        yield c
