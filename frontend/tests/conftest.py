"""Fixture dùng chung cho test frontend.

- Unit test (tests/unit): thay backend bằng dữ liệu giả, không cần mạng hay database.
- Test `backend` và `e2e`: cần một backend THẬT đang chạy với dữ liệu mẫu tổng hợp
  (backend/tests/fixtures/test_areas.geojson). Đặt TEST_BACKEND_URL, ví dụ:
    cd backend && TEST_DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test uv run python -m tests.seed
    cd backend && DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test uv run uvicorn app.main:app --port 8001
    cd frontend && TEST_BACKEND_URL=http://127.0.0.1:8001 uv run pytest
  Không đặt biến này thì các test đó được bỏ qua.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings

# Tài khoản do backend/tests/seed.py tạo, chỉ có trong database test
TEST_PASSWORD = "mat-khau-thu-nghiem"
TEST_BACKEND = os.getenv("TEST_BACKEND_URL")

# Đặt trước khi import app. Không dùng token thật khi test: trang ở chế độ "chưa có token".
os.environ["WEMAP_ACCESS_TOKEN"] = ""
# Biến rỗng bị bỏ qua (env_ignore_empty), nên phải tắt hẳn việc đọc .env của máy
Settings.model_config["env_file"] = None
if TEST_BACKEND:
    os.environ["BACKEND_URL"] = TEST_BACKEND


@pytest.fixture(scope="session")
def backend_url() -> str:
    if not TEST_BACKEND:
        pytest.skip("Chưa đặt TEST_BACKEND_URL (backend đang chạy với dữ liệu mẫu)")
    return TEST_BACKEND


@pytest.fixture(scope="session")
def client(backend_url: str) -> Iterator[TestClient]:
    from app.api_client import close_api
    from app.config import get_settings
    from app.main import app

    get_settings.cache_clear()
    close_api()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def pro_client(client: TestClient) -> Iterator[TestClient]:
    r = client.post("/login", data={"email": "pro@example.test", "password": TEST_PASSWORD})
    assert r.status_code == 200 and "Pro" in r.text
    yield client
    client.post("/logout")
    client.cookies.clear()
