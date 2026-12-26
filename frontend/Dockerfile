# Frontend: trang Jinja2 + HTMX + map.js, gọi backend qua HTTP. Build từ thư mục frontend/.
FROM python:3.12-slim

WORKDIR /srv
# Môi trường ảo đặt ngoài /srv để không bị che khi gắn mã nguồn vào /srv lúc phát triển
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/srv \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir uv==0.5.11

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY . .
ARG INSTALL_OFFLINE_SDK=0
RUN if [ "$INSTALL_OFFLINE_SDK" = "1" ]; then python install_sdk.py; fi

EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
