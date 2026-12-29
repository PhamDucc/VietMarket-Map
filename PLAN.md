# Kế hoạch thực hiện VietMarket Map (tuần 1–5)

Kế hoạch này lấy từ file `docs/reports/Nội dung báo cáo tuần 1–5 VietMarket Map.md` (bản nháp riêng của nhóm, nằm trong `.gitignore`, chỉ có trên máy, không có trên GitHub) và ban đầu đối chiếu với commit `3552ba2` ("Tuần 1-2"). Mỗi việc có ô đánh dấu, người phụ trách gợi ý (theo bảng phân công trong báo cáo), file cần tạo/sửa và điều kiện "xong".

Ký hiệu người phụ trách: **Tùng** (Trần Quang Tùng), **Ánh** (Chu Đức Ánh), **Đức** (Phạm Trung Đức), **Tú** (Lê Đình Tú), **Đăng** (Nguyễn Hải Đăng).

> **Trạng thái ngày 28/12/2026:** phần mã đã làm xong gần hết và chạy tại <https://vietmarketmap.vercel.app>. Còn lại chủ yếu là báo cáo, slide, video và vài mục chưa đánh dấu bên dưới. Việc cần làm tiếp theo xem [docs/viec-can-lam.md](docs/viec-can-lam.md). Chữ nghiêng sau một mục là chỗ khác kế hoạch hoặc phần còn thiếu.

> **Phân công 3 ngày 14–16/12/2026:** xem [worklog.md](worklog.md).

---

## Các quyết định đã chốt trong báo cáo

| Quyết định | Nguồn trong báo cáo | Ảnh hưởng tới code |
| --- | --- | --- |
| **Python là ngôn ngữ chính**: FastAPI cho API, **Jinja2 + HTMX** cho giao diện, pipeline, PDF và test đều bằng Python | Tuần 2 mục 3; tuần 3 mục 1, 4 | Bỏ React/Vite/TypeScript; viết lại giao diện thành template |
| **JavaScript thuần, không framework**: 12 tệp trong `frontend/app/static/js/`; `map.js` điều khiển WeMap GL JS. Điểm số do backend tính, JavaScript chỉ hiển thị, lọc và sắp xếp | Tuần 3 mục 4 (**báo cáo ghi chỉ có `map.js`, cần sửa**) | Chuyển logic `MapView.tsx` sang JS thuần |
| WeMap GL JS và HTMX nạp **qua CDN, cố định phiên bản**; token được backend chèn vào `window.APP_CONFIG` khi render | Tuần 2 mục 1.1; tuần 3 mục 4 | Bỏ `npm install wemap-gl-js`, bỏ `VITE_WEMAP_TOKEN` |
| **Không dùng Redis** | Tuần 2 mục 3; tuần 3 mục 1 | Xóa `cache.py`, service `redis` |
| ~~Một project Python ở thư mục gốc~~ → **Nhóm đổi (13/12/2026): hai ứng dụng Python riêng** `backend/` (JSON API, PostGIS, Alembic, pipeline) và `frontend/` (Jinja2 + HTMX + `map.js`, gọi backend qua HTTP); mỗi bên một `pyproject.toml`, `uv.lock`, `Dockerfile`, `tests/` | Tuần 3 mục 4 (**cần sửa cây thư mục trong báo cáo**) | Xem mục 0.6 |
| Chất lượng mã: **ruff + mypy**; test: **pytest + Playwright cho Python** (e2e) | Tuần 3 mục 4 | Không còn ESLint/Prettier/Vitest |
| Phạm vi thí điểm: đồ uống mang đi, phường Cầu Giấy, lưới 250 m; toàn quốc chỉ cấp tỉnh | Tuần 3 mục 2 | Thu hẹp `BBOX`, thêm `grid_cell` |
| Chấm điểm dùng **bán kính đường thẳng 400 m**. **Vùng phục vụ 5/10/15 phút** đi bộ, xe máy tính trên mạng đường OSM nội bộ, vì WeMap không có dịch vụ này | Tuần 2 mục 1.4; tuần 3 mục 7 (**cần sửa: báo cáo ghi không làm vùng thời gian**) | `backend/app/services/isochrones.py` |

---

## Điểm xuất phát so với mục tiêu (12/12/2026)

| Hạng mục | Đang có | Cần có |
| --- | --- | --- |
| Cấu trúc | `api/`, `web/` (React), `db/init.sql`, `api/scripts/` | `backend/` (`app/`, `pipelines/`, `alembic/`, `tests/`), `frontend/` (`app/`, `tests/`), `data/`, `docs/`, `.github/` ở gốc |
| Giao diện | React + TS: `App.tsx`, `MapView.tsx`, `LeftPanel.tsx`, `RightPanel.tsx` | `frontend/app/templates/` (Jinja2), `partials/` cho HTMX, `frontend/app/static/js/map.js`, `frontend/app/static/css/app.css` |
| Backend | `main.py` gộp endpoint + SQL; `scoring.py` | `backend/app/`: `api/v1/endpoints` → `services` → `repositories`; `schemas`; `/api/v1`. Trang ở `frontend/app/routes.py` |
| Schema DB | `db/init.sql` (sources, admin_units, pois, indicator_values) | Alembic; thêm `grid_cell`, `user`, `project`, `subscription`, `payment`; tên bảng số ít |
| Cache | Redis | Không có |
| Tính điểm | Theo xã/phường, chuẩn hóa min-max | Giữ điểm xã/phường (min-max); thêm điểm ô lưới 250 m với công thức riêng (mục 4.2) và nhãn tin cậy |
| Bản đồ | Map, Source+Layer, click/hover, flyTo, WeGeocoder, WeStyleSelector | Thêm: Marker kéo thả, Popup, gom cụm, WeRouting, reverse geocoding, `preserveDrawingBuffer` |
| Pipeline | `api/scripts/load_*.py` | `pipelines/extract|transform|load`, `python -m pipelines.run <nguồn>` |
| Công cụ | Không có test, lint, CI | ruff, mypy, pytest, Playwright, pre-commit, GitHub Actions, Makefile, `uv.lock` |
| Thương mại | Chưa có | Đăng nhập (phiên lưu trong database), gói dịch vụ, lưu dự án, xuất PDF, (VNPay sandbox) |

---

## Giai đoạn 0 — Chuẩn hóa codebase theo cấu trúc tuần 3 ⭐

Mục tiêu: repo đúng cấu trúc ở mục 4 báo cáo tuần 3; clone về chạy `docker compose up` là có bản đồ. Làm trên nhánh `chore/restructure`, gộp sớm.

**Trạng thái (13/12/2026):** đã làm xong. Ngày 13/12 tách tiếp thành hai ứng dụng `backend/` + `frontend/` (mục 0.6). Đã chạy trên máy: ruff, mypy cho cả hai; backend 35 test (unit + integration PostGIS thật); frontend 27 test (15 unit với backend giả, 8 integration và 4 e2e Playwright với backend thật). Còn lại: các mục chưa đánh dấu bên dưới.

> **Đường dẫn trong PLAN từ đây về sau:** `app/…` (trừ giao diện), `pipelines/`, `alembic/`, `tests/` của phần dữ liệu hiểu là nằm trong `backend/`; `templates/`, `partials/`, `static/js/map.js`, `routes.py` nằm trong `frontend/app/`.

### 0.1 Di chuyển file (Tùng) ✅

Dùng `git mv` để giữ lịch sử.

| Hiện tại | Đã chuyển tới |
| --- | --- |
| `api/app/main.py` | `app/main.py` (tạo app, gắn router API + router trang, mount `static/`); endpoint tách ra `app/api/v1/endpoints/` |
| `api/app/db.py` | `app/db/session.py` (pool psycopg) |
| `api/app/scoring.py` | `app/services/scoring.py` |
| `api/app/cache.py` | **đã xóa** (bỏ Redis) |
| `api/scripts/load_osm.py` | `pipelines/extract/osm.py` + `pipelines/transform/osm.py` + `pipelines/load/osm.py` |
| `api/scripts/load_worldpop.py` | `pipelines/extract/worldpop.py` + `pipelines/load/population.py` |
| `api/scripts/load_population.py`, `export_population_template.py` | `pipelines/extract/population.py` + `pipelines/load/population.py` |
| `api/scripts/common.py` | `pipelines/load/common.py` |
| `api/scripts/seed_demo.py` | `pipelines/load/seed_demo.py` |
| `api/requirements.txt` | `pyproject.toml` + `uv.lock` ở gốc |
| `api/Dockerfile` | `Dockerfile` ở gốc (một image Python, cài bằng uv) |
| `db/init.sql` | `alembic/versions/0001_initial.py` (gồm cả `CREATE EXTENSION`; container db không cần script init) |
| `web/src/MapView.tsx` + `util.ts` | **viết lại** thành `app/static/js/map.js` |
| `web/src/App.tsx`, `LeftPanel.tsx`, `RightPanel.tsx` | **viết lại** thành `app/web/templates/map.html` + `partials/` (từ mục 0.6: `frontend/app/templates/`) |
| `web/src/styles.css` | `app/static/css/app.css` |
| `web/` còn lại (package.json, vite, tsconfig, Dockerfile) | **đã xóa** |
| `docs/mapping-bao-cao.md` | `docs/reports/mapping-bao-cao.md` (đã cập nhật đường dẫn mới) |
| `Nội dung báo cáo tuần 1–5 VietMarket Map.md` | `docs/reports/` |

### 0.2 Khung ứng dụng Python (Tùng, Ánh) ✅

- [x] `app/core/config.py` (pydantic-settings: `DATABASE_URL`, `WEMAP_ACCESS_TOKEN`, …), `core/logging.py`. `core/security.py` và `JWT_SECRET` để đến tuần 5 (mục 5.2).
- [x] **Quyết định:** truy cập DB bằng pool psycopg + SQL thuần trong `repositories/`; SQLAlchemy chỉ dùng làm engine cho Alembic. Migration viết tay (không autogenerate) vì có view, materialized view và chỉ mục không gian. `app/models/` và `db/base.py` chưa tạo; nếu tuần 5 muốn dùng ORM cho `user`/`project` thì thêm khi đó.
- [x] Endpoint ở `app/api/v1/endpoints/{meta,regions,pois,search,survey,scoring}.py`, gom ở `api/v1/router.py` tiền tố `/api/v1`:
  - `/areas` → `GET /api/v1/regions?level=&parent=`
  - `/areas/{code}` → `GET /api/v1/regions/{geo_code}/profile`
  - `/pois` → `GET /api/v1/pois?bbox=&category=`
  - `/search` → `GET /api/v1/search/places?q=` (thêm: tìm theo mã địa bàn, báo rõ khi không có kết quả)
  - `/regions/count` → `POST /api/v1/survey/count` (vùng khảo sát)
  - `/rank` → `POST /api/v1/scoring/rank`
  - `/meta` → `GET /api/v1/meta`; `/health` giữ nguyên
- [x] `app/schemas/` cho dữ liệu vào/ra; `app/repositories/` chứa SQL; `app/services/` chứa nghiệp vụ.
- [x] `pyproject.toml` + `uv.lock`; dev: ruff, mypy, pytest, httpx, pytest-playwright, pre-commit.

### 0.3 Giao diện Jinja2 + HTMX (Đức) ✅

- [x] `app/web/routes.py` (từ mục 0.6: `frontend/app/routes.py`, gọi backend qua `api_client.py`): trang `/` và các mảnh `/ui/search`, `/ui/regions/{geo_code}/profile`, `/ui/ranking`, `/ui/survey-count` (gọi cùng `services` với JSON API).
- [x] `base.html`: WeMap GL JS `0.0.4` (bản duy nhất trên npm) và HTMX `2.0.4` từ unpkg, **cố định phiên bản + SRI**; `window.APP_CONFIG` chèn từ backend. Chưa có token thì không nạp SDK, trang báo hướng dẫn, hai cột bên vẫn dùng được.
- [x] `map.html`: bố cục ba cột; tab Hồ sơ/Xếp hạng bằng radio + CSS (không cần JS).
- [x] `partials/`: `area_profile.html`, `ranking.html` (gồm luôn bảng so sánh), `search_results.html`, `survey_count.html`.
- [x] `app/static/js/map.js`: khởi tạo map, `ensureLayers()` sau `style.load`, click/hover, `flyTo`, WeGeocoder, WeStyleSelector, vẽ vùng khảo sát, chú giải; chọn địa bàn thì `htmx.ajax` nạp hồ sơ.
- [x] Bộ lọc tô màu, độ trong suốt, bật/tắt lớp điểm: `map.js` nghe sự kiện `change`/`input`. Thanh trượt trọng số, "so sánh", "Về trọng số mặc định": form HTMX thuần.
- [x] Đối chiếu chức năng bản React cũ: đủ (tìm kiếm, tô màu theo 4 chỉ số, độ trong suốt, lớp điểm, vẽ vùng + đếm, hồ sơ, xếp hạng, "Vì sao?", so sánh ≤ 5, banner demo, chú giải). Khác biệt nhỏ: số trọng số hiện ở dòng "Trọng số đang dùng" trong kết quả thay vì cạnh thanh trượt (để không phải viết thêm JS).
- [x] Kiểm tra với token WeMap thật: đã thử trên máy và trên trang thật từ 25 tới 28/12/2026.

### 0.4 Pipelines (Tùng) ✅

- [x] `pipelines/run.py`: `python -m pipelines.run osm|worldpop|population-template|population|seed-demo`. Các nguồn `admin_boundaries`, `grid` thêm ở tuần 3–4.
- [x] `data/raw/`, `data/processed/` không commit; `data/samples/test_areas.geojson` (dữ liệu **tổng hợp**, 2 khu + 12 điểm) dùng cho test; từ mục 0.6 chuyển vào `backend/tests/fixtures/`.

### 0.5 Hạ tầng và quy ước (Tùng)

- [x] `docker-compose.yml`: `db` (PostGIS), `backend` chạy `alembic upgrade head` rồi `uvicorn --reload`, `frontend` (từ mục 0.6).
- [x] `Makefile`: `up | down | logs | migrate | seed | demo | worldpop | test | e2e | lint | format | typecheck`.
- [x] `.env.example` (để trống), `.gitignore`, `.dockerignore`, `.editorconfig`, `.pre-commit-config.yaml` (ruff).
- [x] `.github/workflows/ci.yml`: job `backend` (ruff, mypy, pytest với PostGIS) và job `frontend` (ruff, mypy, unit, rồi integration + Playwright với backend thật). Đang chạy trên GitHub cho mỗi PR.
- [x] `.github/pull_request_template.md`.
- [ ] Bảo vệ nhánh `main` trên GitHub (CI xanh + ≥ 1 người duyệt) — chủ repo làm trong Settings → Branches. *Rà 28/12/2026: GitHub báo nhánh `main` chưa được bảo vệ.*
- [x] Test: backend 35 (unit + integration); frontend 27 (15 unit, 8 integration, 4 e2e).
- [x] `README.md` viết lại; `docs/architecture.md`; `docs/data-sources.md` cập nhật lệnh mới.
- [ ] Thành viên có database cũ (tạo bằng `db/init.sql`) phải `docker compose down -v` rồi nạp lại dữ liệu (README mục Xử lý sự cố).

### 0.6 Tách hai ứng dụng frontend / backend (Tùng) ✅

Nhóm chọn (13/12/2026): vẫn code Python là chính nhưng chia thư mục `frontend/` và `backend/`, hai ứng dụng chạy riêng.

- [x] `backend/`: `app/` chỉ còn JSON API `/api/v1` + `/health` (bỏ template, tệp tĩnh, token WeMap); `pipelines/`, `alembic/`, `tests/` (dữ liệu mẫu chuyển vào `tests/fixtures/`, thêm `tests/seed.py` chạy được bằng `python -m tests.seed`). `/meta` và `/scoring/rank` trả thêm nhãn ngắn của trọng số và `max_compare` để frontend không phải chép hằng số nghiệp vụ.
- [x] `frontend/app/`: `main.py`, `config.py` (`BACKEND_URL`, `WEMAP_ACCESS_TOKEN`), `api_client.py` (httpx), `routes.py` (`/`, `/ui/*`, proxy `GET /api/v1/*` để `map.js` không cần CORS), `ui.py`, `templates/`, `static/`. Backend tắt thì trang vẫn hiện và báo "Không kết nối được backend"; mảnh HTMX hiện lỗi tại chỗ.
- [x] Mỗi bên có `pyproject.toml`, `uv.lock`, `Dockerfile`, `.dockerignore`. `docker-compose.yml`: `db`, `backend` (8000, `BACKEND_PORT`), `frontend` (8080, `FRONTEND_PORT`). `data/` ở gốc gắn vào backend tại `/data`.
- [x] Test frontend: unit với backend giả (`httpx.MockTransport`); integration + e2e cần backend thật (`TEST_BACKEND_URL`). CI hai job `backend`, `frontend`. Makefile, README, CLAUDE.md, `docs/architecture.md` cập nhật.
- [x] Sửa cây thư mục, quy ước làm việc và mô tả Prototype v0 trong báo cáo tuần 3 (mục 4, 5) cho khớp.

**Xong khi:** máy sạch chạy `cp .env.example .env && docker compose up` → mở `localhost:8080` thấy bản đồ, `localhost:8000/docs` liệt kê `/api/v1`, `make test` và CI đều xanh. Ghi `[x]/5` thành viên chạy được cho báo cáo tuần 3.

### 0.7 Thiết kế lại giao diện (25/12/2026) ✅
- [x] Một hệ thiết kế cho hai trang: token, font IBM Plex, thành phần dùng chung trong `static/css/app.css`; thanh điều hướng `partials/topbar.html`; `studio.css` chỉ còn phần riêng của trang Phân tích.
- [x] Trang bản đồ: nhóm lớp gập được, tô màu nằm dưới nhãn nền WeMap và nhạt dần khi phóng gần, chú giải là thang liền có cả vùng phục vụ và tuyến, chấm lớn dần theo mức phóng.
- [x] Tab Vị trí: có trạng thái chưa tính, đang tính, kết quả cũ khi đổi lựa chọn.
- [x] Studio: cột công cụ bên trái, bỏ thẻ số liệu, phạm vi báo cáo ghi cạnh nút tải.
- [x] Dưới 1100px bộ lọc thành tab "Lớp", bản đồ luôn hiện; kiểm tra ở 1440, 1280, 768, 390px.
- [x] Bản đồ WeMap trong Studio, tab Mặt bằng.
- [x] Gom cụm điểm (xem 4.7).

---

## Tuần 1–2 — Yêu cầu đã cam kết, phải còn chạy sau khi chuyển sang Jinja2

Đây là các yêu cầu nền ở báo cáo tuần 1 (đặc tả, tiêu chí nghiệm thu) và tuần 2 (tích hợp WeMap). Phần lớn đã có trong bản React; cần bảo đảm bản Jinja2 + `map.js` vẫn đạt, và bổ sung chỗ còn thiếu.

### Bản đồ và thao tác (tuần 1 mục 2; tuần 2 mục 1) ⭐
- [x] Ba mức thu phóng: toàn quốc (34 tỉnh, màu theo chỉ số và năm) → cấp tỉnh (xã/phường) → cấp địa phương (đường, đối thủ, trường, văn phòng, vùng phục vụ). *Đổi cấp bằng ô chọn Cấp địa giới. Chỉ Hà Nội có cấp xã/phường; dân số chỉ có năm 2025.*
- [x] Phóng to, thu nhỏ, chọn địa bàn, xem chi tiết, **quay về cấp hành chính cao hơn**: đường dẫn Việt Nam › Hà Nội ở đầu hồ sơ; nút xem các địa bàn cấp dưới.
- [x] Bật/tắt từng lớp, đổi độ trong suốt, chú giải có đơn vị, năm, nguồn.
- [x] Vẽ hoặc chọn vùng khảo sát; đếm điểm bán, tiện ích, dân số ước tính trong vùng (PostGIS).
- [x] Khoảng cách đường thẳng.
- [x] Bản đồ và biểu đồ/số liệu **đồng bộ** theo địa bàn đang chọn. *Trên trang bản đồ; sang trang Phân tích thì mang theo mã phường.*
- [x] Kích thước điểm nội suy theo zoom (`interpolate`); tô màu bằng `match`/`interpolate`. *Tô màu dùng `step` theo ngưỡng phân vị.*
- [x] Source/Layer thêm sau `style.load` và thêm lại sau khi đổi style.
- [ ] Sửa báo cáo cho khớp code: tuần 2 mục 1.3 ghi `map.addInteraction` nhưng code dùng `map.on("click", layerId, …)` → ghi đúng cách đang dùng (hoặc đổi code nếu SDK có `addInteraction`).

### Dữ liệu và hiển thị trạng thái (tuần 1 mục 3, 4.1; tuần 2 mục 2) ⭐
- [x] Bản ghi chỉ tiêu đủ trường: `indicator_id, geo_code, geography_version, period, value, unit, source_id, observation_status, quality_flag`.
- [x] Ba trạng thái dữ liệu tách rõ: quan sát / ước tính (mô hình) / khảo sát; chỉ tiêu khảo sát ghi cỡ mẫu và cách chọn mẫu. *Dân số mang nhãn tham chiếu. Không có chỉ tiêu khảo sát vì nhóm dùng nguồn thứ cấp.*
- [x] Ghi "chưa có dữ liệu", "ước tính", "cấp tỉnh" ngay tại chỉ số. *Hồ sơ phường không dùng chỉ tiêu cấp tỉnh nên không có nhãn này; danh sách nguồn ghi cấp của từng nguồn.*
- [x] Không tô chỉ tiêu cấp tỉnh khác nhau cho từng phường; không đặt số tuyệt đối và tỷ lệ trên cùng thang màu.
- [x] `docs/data-sources.md`: đánh giá 7 nguồn mức 1/2 theo 7 tiêu chí (cấp địa lý, kỳ, phương pháp, giấy phép, tự động hóa, độ phủ, mức phù hợp). *Đủ 7 tiêu chí cho nguồn chính và danh bạ công ty (28/12/2026).*

### Tìm kiếm (tuần 1 mục 4.2) ⭐
- [x] Tìm theo tên hành chính mới, **mã địa bàn**, gõ có hoặc không dấu (`unaccent`).
- [ ] Tên cũ khi có bảng đối chiếu cũ–mới — *chưa làm, ghi vào hạn chế* (xem "Ngoài phạm vi").
- [x] Bộ lọc không trộn số liệu khác năm/cấp mà không báo: lọc theo nguồn và năm ở Thị trường mở rộng, chú giải ghi thời điểm của số liệu.

### Hỗ trợ quyết định (tuần 1 mục 4.3) ⭐
- [x] Luồng 4 bước: Chọn (ngành hàng, khách, ngân sách) → Khám phá → So sánh (≤ 5 phương án, đổi trọng số) → Xác minh (danh sách giả thuyết cần kiểm tra). Bước "Chọn" hiện chỉ có một ngành hàng; hiển thị dưới dạng lựa chọn cố định.
- [x] Giải thích điểm: yếu tố làm tăng/giảm hạng, dữ liệu thiếu, đổi trọng số có đổi hạng không.
- [x] Nhãn "khảo sát tiếp" cho khu vực điểm cao, tin cậy thấp. *Nhãn thực tế: "Nên khảo sát tiếp, số liệu chưa chắc".*

### Tài liệu tuần 1–2 (Đăng)
- [ ] Điền đủ đường dẫn cho tài liệu tham khảo [1]–[11] (mục 7 tuần 1; hiện còn trong ngoặc vuông).
- [ ] Đối chiếu số liệu 34 tỉnh, 3.321 xã với nguồn chính thức.
- [ ] Điền cột "Kết quả" trong bảng phân công tuần 1, 2.
- [x] Cập nhật `docs/reports/mapping-bao-cao.md` theo đường dẫn file mới (Jinja2/`map.js`) và thêm tuần 3–5. *Rà lại toàn bộ ngày 28/12/2026.*

---

## Tuần 3 — Phạm vi thí điểm, API key, prototype v0, dữ liệu nền, nhu cầu khách hàng

### 3.1 Chốt phạm vi (cả nhóm) ⭐
- [x] Đồ uống mang đi; phường Cầu Giấy; khách 18–35; lưới 250 m; toàn quốc 34 tỉnh. *Ba nhóm khách trong hệ thống: văn phòng, người học, người đi lại.*
- [x] Kiểm tra ranh giới phường Cầu Giấy sau sắp xếp 2025 với nguồn ranh giới đang dùng. *Dùng mã `00166`, phiên bản địa giới VN-2025, ranh giới đã đơn giản hóa.*
- [x] ~~Thu hẹp `BBOX`~~: không còn cần. Bản Hà Nội cắt theo ranh giới 126 xã/phường; `BBOX` chỉ còn trong luồng OSM cũ.

### 3.2 API key WeMap (Đăng) ⭐
- [ ] Gửi yêu cầu theo nội dung mục 3; ghi ngày gửi, ngày phản hồi, ngày chạy thử.
- [ ] Ghi điều kiện sử dụng (giới hạn lượt gọi, tên miền, bản quyền hiển thị).
- [ ] Key chỉ trong `.env`; chia sẻ qua kênh riêng; giới hạn theo tên miền nếu được. *Key chỉ nằm trong `.env` và biến môi trường Vercel; còn việc giới hạn theo tên miền ở phía WeMap.*

### 3.3 Lược đồ dữ liệu (Tùng) ⭐
Migration Alembic cho 6 bảng dữ liệu bản đồ, chỉ mục GIST trên mọi `geom`:
- [x] `admin_unit` (geo_code, name, level, parent_code, valid_from, geom). *Tên bảng trong mã là số nhiều: `admin_units`.*
- [x] `indicator_value` (đủ trường ở trên). *`indicator_values`.*
- [ ] `poi`: thêm `price_range`, `open_hours`, `verify_status` (thay `verified`), `brand` (cho kiểm chứng tuần 4); category gồm quán đồ uống, trường, văn phòng, điểm xe buýt. *Đã có các nhóm điểm; chưa có `price_range`, `open_hours`, `verify_status`, `brand`. Hiện dùng cột `verified`, nhận diện chuỗi theo tên.*
- [x] Lưới 250 m: *đổi so với kế hoạch cũ*, lưu trong tệp dữ liệu nghiên cứu cà phê thay vì bảng `grid_cell`.
- [x] `source` (source_id, name, url, license, accessed_at). *`sources`; ngày lưu ở cột `updated_at`.*

### 3.4 API prototype v0 (Ánh) ⭐
- [x] `GET /api/v1/regions?level=&parent=` (GeoJSON).
- [x] `GET /api/v1/regions/{geo_code}/profile` kèm năm, đơn vị, nguồn từng chỉ tiêu.
- [x] `GET /api/v1/pois?bbox=&category=`.
- [x] Partial HTMX hồ sơ khu vực dùng chung service với endpoint profile.
- [x] Test integration cho 3 endpoint.

### 3.5 Bản đồ prototype v0 (Đức) ⭐
- [x] Token lấy từ `window.APP_CONFIG`, không ghi trong mã.
- [x] Fill layer 34 tỉnh tô theo dân số; click tỉnh → nạp hồ sơ (HTMX) + `flyTo`.
- [x] Circle layer quán/trường/văn phòng/điểm xe buýt, màu theo `category`.
- [x] WeGeocoder.
- [x] Khi chưa có key: thử với GeoJSON trong `backend/tests/fixtures/`.
- [x] Ảnh chụp 1 (Việt Nam theo dân số), ảnh 2 (Cầu Giấy + lớp điểm + hồ sơ).

### 3.6 Nạp dữ liệu (Tùng, Đăng) ⭐
- [x] Ranh giới 34 tỉnh và 126 xã/phường Hà Nội nạp bằng `pipelines/admin.py`, nguồn Vietnamese Provinces Database 5.2.0 (MIT).
- [x] Dân số cấp tỉnh (Cục Thống kê) vào `indicator_value`.
- [x] Dân số phường: *đổi so với kế hoạch cũ*, dùng số tham chiếu trong đề án sắp xếp 2025, nhãn "Tham chiếu". Luồng WorldPop còn trong mã nhưng dữ liệu đang chạy không dùng.
- [x] OSM: quán đồ uống, trường, văn phòng, điểm xe buýt, trục đường chính (cần cho chỉ số A). *14.729 điểm và 208.148 đoạn đường toàn Hà Nội.*
- [x] Đối chiếu trực tuyến thay cho thực địa ([docs/doi-chieu-truc-tuyen.md](docs/doi-chieu-truc-tuyen.md)); báo cáo không ghi "đã xác minh thực địa".
- [x] Bảng số bản ghi cho báo cáo; cập nhật `docs/data-sources.md`. *Đã có hai gói thị trường, danh bạ công ty, Q&Me (28/12/2026).*

### 3.7 Kiểm tra vùng tiếp cận (Tú) ⭐
- [x] Thử WeRouting `foot` và `car`: có trả vùng thời gian không? Ghi kết quả. *Kết quả 25/12/2026:* không có vùng thời gian; máy chủ chỉ nhận `profile=car`, `foot` và `motorcycle` trả 400 ("Available profiles: [car]") dù tài liệu WeMap có liệt kê.
- [x] Dùng bán kính 400/800 m (~5/10 phút đi bộ ở 4,8 km/h); giao diện ghi "bán kính, không phải thời gian di chuyển". *Có vòng và số đếm; giao diện ghi "Khoảng cách thẳng".*

### 3.8 Nhu cầu khách hàng từ nguồn thứ cấp (Tú) ⭐
- [x] Tổng hợp 3–5 báo cáo hoặc nghiên cứu đã công bố về thói quen mua đồ uống; ghi đường dẫn, năm, phạm vi, cỡ mẫu nếu nguồn có nêu. *iPOS và Nestlé (2024, nửa đầu 2026), hai nghiên cứu Q&Me.*
- [x] Bảng nhu cầu – mong muốn theo nhóm khách (sinh viên, nhân viên văn phòng); mỗi dòng có nguồn hoặc ghi "giả thuyết của nhóm". *Ba nhóm khách, ghi là giả định.*
- [x] Ghi rõ phạm vi và giới hạn của từng nguồn. Kết quả lưu trong `docs/customer-study.md`.

### 3.9 Báo cáo tuần 3 (Đăng)
- [ ] Điền mọi ô `[ ]` bằng số liệu thật, dán ảnh, cập nhật phân công và vướng mắc; lưu vào `docs/reports/`.

---

## Tuần 4 — Hỗ trợ quyết định

### 4.1 Lưới 250 m và chỉ số thành phần (Tùng) ⭐
- [x] `pipelines/cau_giay_grid.py`: lưới 250 m trong hệ mét UTM 48N (EPSG:32648), cắt theo ranh phường, đổi về 4326; 82 ô.
- [x] Tính cho mỗi ô: số điểm hút khách (trường, trạm xe, văn phòng, chợ) trong bán kính thẳng 400 m và số quán OSM trong ô. *Đổi so với kế hoạch cũ:* không chia dân số xuống ô, vì chỉ có dân số cả phường, chia đều sẽ tạo ra số không có căn cứ.
- [x] Lưu lưới và chỉ số trong tệp dữ liệu nghiên cứu cà phê, không ghi vào `indicator_values`.

### 4.2 Điểm cơ hội và điểm tin cậy (Ánh) ⭐
- [x] **Hai công thức, không trộn với nhau:**
  - *Xã/phường* (tab Xếp hạng, `services/scoring.py`): `0,40Q + 0,33A + 0,27(1 − C)`, là trọng số 30/25/20 quy về 100% sau khi bỏ chỉ số nhu cầu D. Q là dân số, A là trường, văn phòng, bến xe trên km², C là quán cà phê trên km². Chuẩn hóa min-max; người dùng đổi được trọng số. Thứ hạng giống cách viết `0,40Q + 0,33A − 0,27C`, chỉ khác một hằng số.
  - *Ô lưới 250 m Cầu Giấy* (`pipelines/coffee_score.py`): 60% điểm hút khách + 40% ít cạnh tranh; mỗi phần chia cho giá trị lớn nhất trong các ô đủ điều kiện. Trọng số cố định.
- [x] Trả phần đóng góp từng chỉ số cho mỗi ô: hút khách tối đa 60, ít cạnh tranh tối đa 40, cộng lại đúng bằng điểm.
- [ ] `services/confidence.py`: 3 tiêu chí (% quán đã xác minh trong 400 m, độ mới, số chỉ số ước tính) → Cao/TB/Thấp. *Có điểm tin cậy dạng khác trong `scoring.py`: 70% độ đủ dữ liệu, 30% tỷ lệ xác minh, giảm khi dân số là ước tính hoặc demo.*
- [ ] Nhãn "Cần khảo sát thêm" cho ô top 20% S nhưng tin cậy thấp (cần kiểm tra tại chỗ). *Ô có nhãn "Ít tín hiệu", "Thiếu điểm hút khách"; chưa có nhãn riêng cho ô top 20%.*
- [x] Phân tích độ nhạy theo xã/phường: *đổi so với kế hoạch cũ*, tăng giảm từng trọng số 20% (7 kịch bản), đếm nơi luôn ở nhóm 5 đầu: 4/5. Lưới dùng trọng số cố định nên không có phần này.
- [x] Unit test chuẩn hóa, công thức, phân loại tin cậy (không cần DB). *`backend/tests/unit/test_scoring.py`.*

### 4.3 Tìm kiếm (Ánh) ⭐
- [x] Địa danh: tên + mã hành chính với `unaccent`; địa chỉ qua WeGeocoder. *Xã/phường tìm theo tên, mã; địa chỉ tìm bằng ô của WeMap.*
- [x] Theo tiêu chí: `GET /api/v1/coffee/grid?max_cafes=&school_m=` lọc ô lưới Cầu Giấy. Không có `/search` riêng và không lọc theo điểm tối thiểu.
- [x] Theo vùng phục vụ: đa giác tự vẽ, vòng 400/800 m, vùng 5/10/15 phút.
- [ ] Kết quả luôn ghi năm, cấp dữ liệu, nguồn; không có kết quả thì báo rõ. *Không có kết quả thì đã báo rõ; kết quả tìm địa danh chưa kèm năm và nguồn.*

### 4.4 Giao diện ba cột và so sánh (Đức) ⭐
- [x] Lớp lưới tô theo điểm ô; chú giải thang 0–100 + công thức đang dùng (60% hút khách, 40% ít cạnh tranh, khác công thức S ở mục 4.2).
- [x] Ô tin cậy thấp: viền nét đứt; nhãn thực tế là "Ít tín hiệu", "Thiếu điểm hút khách", "Thiếu diện tích".
- [x] Thẻ ô trên bản đồ và trong Phân tích: điểm, đóng góp từng phần, nhãn tin cậy, số điểm hút khách, số quán, trường gần nhất, 3 điểm hút khách gần nhất. *Đổi so với kế hoạch cũ:* lưới không có dân số nên không có phần Q.
- [x] Thanh trượt trọng số cập nhật bảng xếp hạng xã/phường (gói Pro). *Đổi so với kế hoạch cũ:* lưới dùng trọng số cố định nên không tô lại.
- [x] So sánh tối đa 5 xã/phường, cập nhật khi kéo trọng số. *Đổi so với kế hoạch cũ:* so sánh phường, không so sánh ô.
- [x] WeStyleSelector: thêm lại mọi source/layer sau `style.load`.

### 4.5 Phân tích vị trí bằng Marker (Tùng: backend, Đức: `map.js`) ⭐
- [ ] `POST /api/v1/locations/analyze {lng, lat}` → số quán 400/800 m, quán gần nhất + khoảng cách, số trường/văn phòng/điểm xe buýt 400 m, dân số ước tính 400 m, S + tin cậy của ô chứa điểm (`ST_Buffer` trên `geography`). *API đã trả số quán, quán gần nhất, các nhóm điểm, dân số ước tính cho hai vòng; chưa trả điểm và độ tin cậy của ô chứa điểm.*
- [x] Marker kéo thả, vẽ hai vòng 400/800 m. *Đổi so với kế hoạch cũ:* số liệu hiện ở tab Vị trí thay cho Popup; vòng chỉ có viền để không che bản đồ.
- [x] Reverse geocoding: địa chỉ gần điểm A, B bằng `weGeoCoderProvider(...).reverse` của WeMap SDK.
- [x] Phiên bản WeMap GL JS đã kiểm tra: `0.0.4`, cố định ở `ui.WEMAP_SDK` kèm mã SRI.

### 4.6 WeRouting trong hồ sơ vị trí (Tú) ⭐
- [x] Chỉ đường bằng WeMap trong `map.js`: dùng `weRoutingProvider` (Route API v2), tuyến ô tô. Đi bộ và xe máy dùng mạng OSM nội bộ, có ghi rõ nguồn, vì WeMap chưa mở profile `foot`.
- [x] Thẻ ô lưới liệt kê 3 điểm hút khách gần nhất; bấm một điểm thì đặt điểm đó làm B, ô làm A và vẽ tuyến. WeMap chỉ có tuyến ô tô; bản đồ nội bộ dùng đi bộ. Tab Vị trí thì người dùng tự chọn điểm đi.
- [ ] Ghi chú S vẫn dùng bán kính đường thẳng vì giới hạn API.

### 4.7 Gom cụm điểm (Đức)
- [x] Source `cluster: true, clusterMaxZoom: 14, clusterRadius: 40`; layer cụm (`step` theo `point_count`), layer số lượng, layer điểm lẻ theo `category`.
- [x] Click cụm → `getClusterExpansionZoom` rồi phóng tới; thêm lại sau đổi style. *Đã thử trên WeMap thật; bản đồ nội bộ có test tự động.*

### 4.8 Kiểm chứng bằng cửa hàng chuỗi (Đăng: dữ liệu, Ánh: tính toán) ⭐
- [x] Cửa hàng chuỗi nhận diện theo tên (Highlands Coffee, The Coffee House, Phúc Long, Cộng Cà Phê), không dùng thẻ `brand`, không đi thực địa: 10 điểm ở Cầu Giấy, 251 bản ghi toàn Hà Nội.
- [x] Tạm loại khỏi lớp đối thủ, tính lại điểm, đo % nằm trong top 20% ô (mốc ngẫu nhiên 20%).
- [x] Script `pipelines/coffee_holdout.py`, `customer_validation.py`, `chain_benchmark.py`; kết quả và diễn giải ở `docs/customer-study.md`.

### 4.9 Đưa nhu cầu khách hàng vào sản phẩm (Tú) ⭐
- [x] So mức giá trong thực đơn chuỗi với mức chi trong báo cáo thị trường. *6/14 món mẫu trong 35.000 đ.*
- [x] Hiện phần tóm tắt trong hồ sơ phường Cầu Giấy, kèm nguồn và cấp dữ liệu.
- [ ] Rút ra 2–3 nhận định và nêu ảnh hưởng tới cách chọn vị trí. *Đã có nhận định cho Cầu Giấy trong `docs/customer-study.md`; còn đưa vào báo cáo.*

### 4.10 Kiểm thử (Đăng) ⭐
10 ca ở mục 10 tuần 4; tự động hóa bằng pytest (đếm, điểm) và Playwright (drill-down, đổi trọng số, Marker, cụm, đổi style):
- [x] Drill-down Việt Nam → phường, đúng mã hành chính. *Test `test_move_between_admin_levels` đi lên cấp tỉnh rồi xuống phường; cấp Việt Nam đã thử tay.*
- [x] Bản đồ và số liệu đồng bộ. *Test bấm tên ở bảng xếp hạng mở đúng hồ sơ.*
- [x] Trọng số cạnh tranh = 0 → thứ hạng đổi.
- [x] Đếm trong vùng khớp đếm tay.
- [x] Marker: số quán 400 m khớp đếm tay. *Test `test_rings` với dữ liệu mẫu đếm được trước.*
- [x] Chỉ đường: tuyến ô tô qua WeMap và tuyến đi bộ qua OSM đều vẽ được. WeMap chưa nhận `foot`.
- [x] Cụm tách đúng, tổng số điểm không đổi (zoom 11 → 15). *Test tự động trên bản đồ nội bộ: 20 điểm gộp rồi tách vẫn đủ 20.*
- [x] Đổi style không mất lớp. *Thử tay với WeMap thật ngày 27/12/2026; chưa có test tự động.*
- [x] Nhãn ước tính/thiếu dữ liệu hiện rõ.
- [x] Thời gian phản hồi trên trang thật, đo 28/12/2026 từ một máy, 6 lần mỗi loại, gồm cả đường truyền. Trung vị: hồ sơ 0,48 giây, tìm kiếm 0,62 giây, phân tích vị trí 1,04 giây. Lần chậm nhất 1,6 giây; mở trang lúc hệ thống ngủ có lần 9,5 giây.

### 4.11 Báo cáo tuần 4 (Đăng)
- [ ] Ảnh chụp 3–6, bảng kết quả, phân công, vướng mắc.

---

## Tuần 5 — Thương mại điện tử, triển khai, tổng kết

### 5.1 Mô hình kinh doanh (Tú) ⭐
- [x] `docs/business-model.md`: khách hàng, giá trị, nguồn thu, kênh; 3 gói (Miễn phí / Pro / Doanh nghiệp) và giá (Pro 149.000 đ/30 ngày); ghi rõ giá chưa kiểm chứng.

### 5.2 Tài khoản và quyền theo gói (Ánh: backend, Đức: trang) ⭐
- [x] Migration `0013` cho người dùng, phiên, gói, lượt dùng. 
- [x] Migration `0014` cho `payments`.
- [x] Migration `0015` cho `projects` (tên, vị trí Marker, trọng số, ô đang so sánh, ngày tạo).
- [x] Argon2; dùng phiên lưu trong database thay cho JWT để đăng xuất có hiệu lực ngay. *Kế hoạch cũ:* `core/security.py`, JWT. Với giao diện render phía server, lưu JWT trong cookie `HttpOnly` (kèm chống CSRF cho form) để HTMX và `map.js` gửi kèm tự động.
- [x] Migration `0016` (phiên bản chính sách đã đồng ý); đổi mật khẩu, xóa tài khoản.
- [x] Trang `/terms`, `/privacy`, `/refund`, chân trang, trang xem lại đơn `/checkout`; đối chiếu luật ở [docs/legal.md](docs/legal.md).
- [x] `POST /api/v1/account/register|login|logout`, `GET /api/v1/account/access`; trang `/register`, `/login`, `/account`.
- [x] `services/plans.py`: `require(...)` cho chỉnh trọng số, so sánh mặt bằng, xuất tệp; gợi ý địa điểm và vùng phục vụ có hạn mức 5 lượt/ngày → tài khoản miễn phí nhận **403**.
- [x] Trang gói dịch vụ `/pricing`.
- [x] Test 403 với tài khoản miễn phí, 200 với Pro (`backend/tests/integration/test_accounts.py`).

### 5.3 Lưu và mở lại dự án (Ánh, Đức) ⭐
- [x] CRUD `/api/v1/projects`; chỉ chủ dự án truy cập được.
- [x] Trang `/projects`; mở lại khôi phục đúng Marker, trọng số, danh sách so sánh.

### 5.4 Xuất báo cáo PDF (Ánh, Đức) ⭐
- [x] Báo cáo Studio (PDF, Excel) và báo cáo lưới Cầu Giấy (PDF, có vẽ lưới) dựng bằng **ReportLab**, thay cho WeasyPrint để không phải cài thư viện hệ thống.
- [x] Ảnh nền WeMap trong PDF của dự án đã lưu: trang `/projects/<id>/report` chụp bằng WeMap SDK (`preserveDrawingBuffer`) rồi gửi về ghép. WeMap lỗi hoặc không có khóa thì vẽ từ dữ liệu OSM.
- [x] Xuất PDF thẳng từ dự án đã lưu, cả ba loại (bản đồ, so sánh mặt bằng, ô lưới): nút **Tải PDF** ở `/projects` và sau khi lưu trên bản đồ; cần gói Pro. Số liệu tính lại lúc tải.
- [x] Sang Phân tích hoặc trang khác rồi quay về bản đồ vẫn còn nhóm khách, ngân sách, địa bàn, điểm A/B, danh sách so sánh và tab (`vmm.view` trong `sessionStorage`, tự xóa khi đóng thẻ).
- [ ] Nội dung: ảnh bản đồ, địa chỉ, số liệu vị trí, S + đóng góp, tin cậy, nhãn "ước tính", nguồn, ngày xuất, © WeMap, © OpenStreetMap contributors, câu "không phải khuyến nghị đầu tư". *PDF của dự án đã có nền WeMap, tọa độ, điểm và đóng góp, tin cậy, nguồn, ngày xuất, câu lưu ý; thiếu địa chỉ của điểm A.*

### 5.5 Thanh toán VNPay sandbox (Ánh) — *tùy chọn*
- [x] Đã trả thử, hủy đơn và nhận IPN trên trang thật (27/12/2026). URL thanh toán có chữ ký → thẻ thử → IPN kiểm tra chữ ký + số tiền → nâng gói, ghi `payment`.

### 5.6 Triển khai và CI (Tùng) ⭐
- [x] Triển khai lên Vercel (hai dự án `frontend`, `backend`) với PostGIS trên Neon; các bước ở mục 5 của [viec-can-lam.md](docs/viec-can-lam.md). Token WeMap giới hạn theo tên miền demo.
- [x] Biến production (`DATABASE_URL`, `INTERNAL_API_KEY`, khóa VNPay) không nằm trong repo. *`.env` nằm trong `.gitignore`, không có trong repo.*
- [x] CI cho mọi PR; badge trong README.
- [ ] Mở link trên máy chưa cài gì, đi hết [kịch bản demo](docs/kich-ban-demo.md).

### 5.7 Sửa lỗi và rà nguồn (cả nhóm)
- [ ] Sửa lỗi từ kiểm thử tuần 4.
- [ ] Rà nguồn và giấy phép trong `docs/data-sources.md` và bảng `source`. *Tài liệu đã rà; còn chờ quyết định về danh bạ công ty.*

### 5.8 Nghiệm thu cuối (Đăng) ⭐
11 tiêu chí ở mục 4 tuần 5, ghi Đạt/Chưa, nêu lý do tiêu chí đạt một phần (chưa xác minh thực địa, chưa có bảng đối chiếu cũ–mới).

### 5.9 Sản phẩm bàn giao
- [ ] `docs/user-guide.md` có ảnh (Tú/Đăng).
- [ ] Video demo 3–5 phút theo [kịch bản 10 bước](docs/kich-ban-demo.md) (Đăng).
- [ ] Slide: bài toán, kiến trúc, tích hợp WeMap, mô hình điểm, kết quả, mô hình kinh doanh (Tú).
- [x] Số liệu cho báo cáo: ba ô cao nhất là `00166-2326-9307` (83,7), `00166-2326-9306` (80,6), `00166-2325-9307` (76,0); nhận định và kết quả kiểm chứng ở [customer-study.md](docs/customer-study.md). Kiểm chứng lưới chưa đạt nên điểm ô chỉ để tham khảo.
- [ ] Báo cáo tổng kết + tỷ lệ đóng góp từng thành viên (Đăng).

---

## Ngoài phạm vi đồ án (ghi vào "Hạn chế" / "Hướng phát triển")

Các mục được nêu ở tuần 1–2 nhưng không làm trong 5 tuần; chỉ cần ghi rõ trong báo cáo, không cần code:

- Bảng đối chiếu địa bàn cũ–mới và tìm theo tên cũ.
- Vùng 5–10–15 phút theo tình hình giao thông thực tế; bản hiện tại tính trên mạng đường OSM với tốc độ cố định.
- Lớp bổ sung ưu tiên 2–3: sức mua, hoạt động kinh tế, dòng người theo giờ, giá mặt bằng, đất và quy hoạch, rủi ro ngập, mùa vụ, đèn đêm VIIRS, dữ liệu POS/CRM.
- Nhiều ngành hàng, nhiều địa bàn; cache và vector tiles khi mở rộng.

---

## Thứ tự phụ thuộc chính

```
Giai đoạn 0 (cấu trúc, Jinja2 + map.js, migration, CI)
  ├─> Kiểm lại yêu cầu tuần 1–2 trên giao diện mới
  ├─> 3.3 Lược đồ ─> 3.6 Nạp dữ liệu ─> 4.1 Lưới + chỉ số ─> 4.2 Điểm/tin cậy ─> 4.3 Tìm kiếm
  │                                                         │                 └─> 4.8 Kiểm chứng
  │                                                         └─> 4.5 Phân tích vị trí ─> 4.6 WeRouting
  ├─> 3.5 Bản đồ v0 ─> 4.4 Ba cột + so sánh, 4.7 Gom cụm
  └─> 3.8 Nhu cầu khách hàng (nguồn thứ cấp) ─> 4.9 Đưa vào hồ sơ Cầu Giấy
4.2 + 4.5 ─> 5.2 Tài khoản/quyền ─> 5.3 Dự án ─> 5.4 PDF ─> (5.5 VNPay)
Tất cả ─> 5.6 Triển khai ─> 5.8 Nghiệm thu ─> 5.9 Video, slide, báo cáo
```

Làm song song ngay, không cần code: xin key WeMap (3.2), tổng hợp nhu cầu khách hàng từ nguồn thứ cấp (3.8), đối chiếu quán trực tuyến (3.6), thu thập cửa hàng chuỗi (4.8), mô hình kinh doanh (5.1), bổ sung tài liệu tham khảo tuần 1.

## Quy ước làm việc (theo mục 4 tuần 3)

- Python cho mọi thứ; JavaScript thuần trong `frontend/app/static/js/`, không tính điểm.
- Phần cập nhật tại chỗ dùng HTMX + `partials/`, không viết thêm JavaScript.
- Endpoint chỉ nhận/trả `schemas`; nghiệp vụ trong `services`; SQL trong `repositories`.
- Schema chỉ đổi qua Alembic migration.
- Nhánh `feature/<việc>` / `fix/<lỗi>`; PR cần CI xanh + 1 người duyệt; `main` được bảo vệ.
- Commit theo Conventional Commits: `feat:`, `fix:`, `docs:`, `test:`, `chore:`.
- ruff + mypy; pre-commit chạy ruff; phiên bản khóa bằng `uv.lock`, CDN cố định phiên bản.
- Không commit `.env`, `data/raw/`, `data/processed/`.
- Chỉ điền vào báo cáo những gì có bằng chứng (ảnh, số liệu chạy thật).
