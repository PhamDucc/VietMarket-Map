# Backend: JSON API + migration + pipeline. Build từ thư mục backend/.
FROM python:3.12-slim

WORKDIR /srv
# Môi trường ảo đặt ngoài /srv để không bị che khi gắn mã nguồn vào /srv lúc phát triển
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/srv \
    PYTHONUNBUFFERED=1

# libexpat1: rasterio (đọc GeoTIFF WorldPop) cần thư viện này, image slim không có sẵn
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.5.11

# Cài thư viện trước (tận dụng cache khi chỉ đổi mã nguồn); dev gồm pytest, ruff, mypy
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY . .

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
