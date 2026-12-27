# Lệnh tắt cho cả nhóm. Trên Windows không có `make` thì chạy trực tiếp lệnh bên dưới mỗi mục (xem README).
.PHONY: hanoi hanoi-stop up down logs migrate seed demo worldpop test e2e lint format typecheck

up:        ## khởi động db + backend + frontend
	docker compose up -d --build

hanoi:     ## Bản Hà Nội đầy đủ, SDK offline, dữ liệu cục bộ và PostGIS riêng
	docker compose -f compose.submit.yml up -d --build --wait --wait-timeout 1800

hanoi-stop:
	docker compose -f compose.submit.yml stop

down:
	docker compose down

logs:
	docker compose logs -f backend frontend

migrate:   ## áp dụng migration mới nhất
	docker compose exec backend alembic upgrade head

seed:      ## nạp ranh giới và điểm từ OpenStreetMap
	docker compose exec backend python -m pipelines.run osm

demo:      ## dữ liệu DEMO ngẫu nhiên, chỉ để thử giao diện
	docker compose exec backend python -m pipelines.run seed-demo

worldpop:  ## dân số ước tính từ WorldPop (cần file trong data/raw/)
	docker compose exec backend python -m pipelines.run worldpop

test:      ## backend: unit + integration (DB test riêng) · frontend: unit (backend giả)
	docker compose exec db psql -U vmm -d vmm -tc "SELECT 1 FROM pg_database WHERE datname='vmm_test'" | grep -q 1 \
	  || docker compose exec db createdb -U vmm vmm_test
	docker compose exec -e TEST_DATABASE_URL=postgresql://vmm:vmm@db:5432/vmm_test backend pytest
	docker compose exec frontend pytest -m "not backend"

e2e:       ## frontend + backend thật + Playwright, chạy trên máy (cần uv; xem README mục Test)
	cd backend && TEST_DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test uv run python -m tests.seed
	cd backend && DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test uv run uvicorn app.main:app --port 8001 & \
	  pid=$$!; sleep 4; cd frontend && TEST_BACKEND_URL=http://127.0.0.1:8001 uv run pytest; s=$$?; kill $$pid; exit $$s

lint:
	docker compose exec backend ruff check .
	docker compose exec backend ruff format --check .
	docker compose exec frontend ruff check .
	docker compose exec frontend ruff format --check .

format:
	docker compose exec backend ruff check --fix .
	docker compose exec backend ruff format .
	docker compose exec frontend ruff check --fix .
	docker compose exec frontend ruff format .

typecheck:
	docker compose exec backend mypy
	docker compose exec frontend mypy
