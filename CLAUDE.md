# CLAUDE.md

Hướng dẫn cho Claude Code khi làm việc trong repo này.

## Dự án

VietMarket Map: đồ án nhóm 5 sinh viên (môn Các hệ thống Thương mại điện tử). Hệ thống nghiên cứu thị trường cho **một tỉnh, thành (Hà Nội)**: địa giới, xã/phường, đường và ngõ, PoI, dân số, công ty, hiển thị trên bản đồ số WeMap, giúp chọn khu vực đáng khảo sát để mở cửa hàng. Dữ liệu phủ 126 xã/phường Hà Nội; thí điểm sâu: **đồ uống mang đi tại phường Cầu Giấy (`00166`)**; toàn quốc chỉ ở cấp tỉnh.

- Kế hoạch và tiến độ: [PLAN.md](PLAN.md) (Giai đoạn 0, tuần 1–5, việc nào ⭐ là bắt buộc cho nghiệm thu).
- Việc còn lại và thứ tự ưu tiên: [docs/viec-can-lam.md](docs/viec-can-lam.md).
- Yêu cầu gốc: `docs/reports/Nội dung báo cáo tuần 1–5 VietMarket Map.md`. File này nằm trong `.gitignore` (chỉ có trên máy, **không được đưa lên GitHub**); nếu không có thì hỏi người dùng. Khi yêu cầu trong báo cáo và code khác nhau, báo cho người dùng thay vì tự chọn.
- Theo dõi tiến độ từng mục báo cáo: [docs/reports/mapping-bao-cao.md](docs/reports/mapping-bao-cao.md) (✅ đã làm, 🟡 một phần, ❌ chưa, 📝 việc của nhóm, ⛔ ngoài phạm vi; kèm mã nguồn và ảnh cần chụp). File này được push lên GitHub.
- Tài liệu theo mảng: [research-hanoi.md](docs/research-hanoi.md) (kết quả, cách nạp lại dữ liệu), [market-services.md](docs/market-services.md) (gợi ý địa điểm, vùng phục vụ), [company-map.md](docs/company-map.md) (lớp công ty V/A/B/C/I/E…), [handoff-person-1.md](docs/handoff-person-1.md) (hợp đồng API cho giao diện), [data-sources.md](docs/data-sources.md) (nguồn, giấy phép), [legal.md](docs/legal.md) (đối chiếu pháp luật).

Người dùng và nhóm viết tiếng Việt: trả lời, comment, docstring, thông báo giao diện và commit message đều bằng tiếng Việt.

## Quy tắc bắt buộc

- **Không tự chạy `git commit`, `git push` hay tạo/xóa nhánh.** Để thay đổi trong working tree; cuối câu trả lời viết sẵn lệnh `git add` / `git commit -m "..."` (message tiếng Việt, Conventional Commits: `feat:`, `fix:`, `docs:`, `test:`, `chore:`) để người dùng tự chạy.
- **Không bịa số liệu.** Chỗ `[ ]` trong báo cáo là số liệu nhóm phải đo thật. Dữ liệu demo/ước tính luôn phải gắn nhãn (`observation_status`: `observed` | `modeled` | `survey` | `demo` | `reference`; dân số hiện là `reference`, số tham chiếu theo đề án 2025).
- **Bắt buộc dùng WeMap SDK/API cho phần bản đồ.** Tính năng bản đồ mới phải ưu tiên WeMap; chỗ WeMap không đáp ứng mới dùng dữ liệu OSM nội bộ và phải ghi rõ nguồn. Không gán nhãn WeMap cho kết quả từ OSM.
- **Làm xong một việc thì cập nhật `docs/reports/mapping-bao-cao.md`** (trạng thái, mã nguồn, ngày "Cập nhật lần cuối") và đánh dấu mục tương ứng trong `PLAN.md`. Chỉ đánh ✅ khi code đã có và test qua.
- **Không commit bí mật hay dữ liệu lớn:** `.env`, `data/raw/`, `data/processed/`, `data/exports/` (có danh bạ công ty nội bộ). Token WeMap chỉ nằm trong `.env`.

## Kiến trúc

Hai ứng dụng Python riêng, chạy bằng Docker Compose (`db` PostGIS + `backend` cổng 8000 + `frontend` cổng 8080). Frontend gọi backend qua HTTP; frontend không có SQL, không tính điểm. Chi tiết: [docs/architecture.md](docs/architecture.md).

```
backend/                    JSON API + dữ liệu. pyproject.toml, uv.lock, Dockerfile riêng
  app/
    main.py                 create_app(): gắn /api/v1 và /health (không có template, không có static)
    core/config.py          Settings (pydantic-settings, đọc env + ../.env, env_ignore_empty)
    db/session.py           pool psycopg; query()/query_one() trả list[dict]
    repositories/           SQL PostGIS thuần (không ORM); nơi đặt SQL mới
    services/               nghiệp vụ: scoring.py (điểm tab Xếp hạng, thuần Python), recommendations.py
                            (gợi ý địa điểm), isochrones.py và offline_route.py (mạng đường OSM),
                            studio*.py (Studio, PDF/Excel), wemap*.py (WeMap phía máy chủ, mặc định tắt)
    schemas/                Pydantic vào/ra của JSON API
    api/v1/endpoints/       JSON API /api/v1/*
  pipelines/                nạp dữ liệu Hà Nội: admin, hanoi_import, companies, company_map… (mỗi tệp một CLI);
                            run.py + extract/ transform/ load/ là luồng OSM/WorldPop/demo cũ
  alembic/versions/         migration viết tay (SQL), 0001 → 0016
  tests/                    unit/ (không DB) · integration/ (DB test) · fixtures/test_areas.geojson
                            (dữ liệu TỔNG HỢP) · seed.py (python -m tests.seed: tạo lại DB test)
frontend/                   Giao diện. pyproject.toml, uv.lock, Dockerfile riêng
  app/
    main.py                 create_app(): router trang, /static, /health, xử lý BackendError
    config.py               BACKEND_URL, WEMAP_ACCESS_TOKEN, CONTACT_EMAIL
    api_client.py           BackendClient (httpx) gọi /api/v1 của backend; get_api() là dependency
    routes.py               "/", "/studio", mảnh HTMX /ui/*, proxy /api/v1/* theo danh sách cho phép
                            (READ_ROUTES cho GET, ANALYSIS_ROUTES cho POST)
    ui.py                   hằng số giao diện, filter fmt
    templates/              base.html, map.html, studio.html, partials/*.html (topbar.html dùng chung hai trang)
    static/js/              12 tệp. Bản đồ: map.js (WeMap, tab Vị trí), local-map.js (SVG dự phòng),
                            company-layers.js, road-layer.js, research-map.js, expansion-map.js;
                            Studio: studio.js, customer.js, coffee.js, cells.js, expansion-studio.js;
                            dùng chung: expansion.js
    static/css/               app.css (token + thành phần chung + trang bản đồ), studio.css (riêng trang Phân tích)
  tests/                    unit/ (backend giả) · integration/ + e2e/ (cần backend thật)
data/                       raw/, processed/, exports/ (không commit); gắn vào backend tại /data
```

Luồng: frontend gọi `/api/v1/meta` rồi render ba cột → `map.js` lấy GeoJSON từ `/api/v1/regions`, `/api/v1/pois` **của frontend** (proxy sang backend) → chọn địa bàn thì `map.js` gọi `htmx.ajax` nạp `/ui/regions/{geo_code}/profile` (frontend gọi backend, render partial). Xếp hạng là form HTMX `POST /ui/ranking` → backend `POST /api/v1/scoring/rank`.

Trang mở ở tab **Chọn** (`/ui/start` → `GET /api/v1/coffee/start`, `services/start.py`): nhóm khách và ngân sách một ly, được gửi kèm khi mở hồ sơ và lập danh sách xác minh.

Tab **Vị trí** (`partials/site_panel.html`): `/ui/recommendations`, `/ui/isochrones`, `/ui/route` trả partial kèm GeoJSON trong `data-geo`; `map.js` đọc sau `htmx:afterSwap` để vẽ. Điểm A là cửa hàng, B là điểm đi; điểm đổi thì xóa kết quả cũ. Tuyến ô tô gọi `wemapgl.weRoutingProvider` ngay trong trình duyệt, chỉ khi người dùng bấm.

Không có token, hoặc WeMap lỗi 401/403/429/mạng: trang chuyển sang `/?map=local` dùng `local-map.js`. Lớp bản đồ mới phải chạy được ở cả hai chế độ hoặc báo rõ là không có.

Schema (migration 0001–0016; 0016 là `users.policy_version`; 0015 là `projects`; 0014 là `payments`; 0013 là `users`, `user_sessions`, `subscriptions`, `feature_usage`, `auth_attempts`): `sources`, `admin_units`, `pois`, `indicator_values`, `road_segments`, `companies`, `company_locations`, `location_reviews`, `market_measurements`, `address_candidates`, `company_map_evidence`, `company_map_extension`, `company_guides`, `company_references`; materialized view `area_stats` (phải `REFRESH` sau khi nạp điểm), view `area_overview` (hồ sơ, xếp hạng xã/phường đọc từ đây). Vùng phục vụ và chỉ đường đọc `data/raw/hanoi_network.npz`, không đọc database.

**Tài khoản và gói:** quyền kiểm tra ở backend, trong `services/plans.py` (`require`, `authorize`, `site_tool_use`); endpoint trả phí mới phải gắn vào đây. Frontend giữ cookie phiên, gửi `Authorization: Bearer` qua `BackendClient.for_token`; `account.py` có các trang và lớp chống CSRF. Lỗi quyền có dạng `detail: {code, feature, message}`. Thanh toán: `services/vnpay.py` (chữ ký, tra cứu), `services/payments.py` (đơn, IPN); gói chỉ mở theo dữ liệu có chữ ký của VNPay: IPN, tra cứu, hoặc kết quả trên trang quay về khi tra cứu không trả lời được (sandbox đang lỗi 99). Chỉ dùng máy chủ sandbox; thiếu `VNPAY_TMN_CODE` hoặc `VNPAY_HASH_SECRET` thì không mở thanh toán. `PLANS_ENFORCED=false` mở hết; `backend/tests/__init__.py` đặt sẵn giá trị này.

**Vercel:** biến `VERCEL` đổi cách nối database (`session.py`), bắt buộc khóa nội bộ (`core/internal_key.py`) và cho tải tệp từ kho riêng tư. Mã đọc tệp trong `data/` lúc chạy phải đi qua `ready()` của `core/datafiles.py` và có tên trong `pipelines/publish_data.py`. Không thêm `rasterio` vào mã của `app/`. Dữ liệu CDN được giữ khai ở `PUBLIC_DATA` trong `routes.py`: không thêm đường dẫn có kiểm tra gói. Hướng dẫn: [docs/deploy-vercel.md](docs/deploy-vercel.md).

**WeMap trong Studio:** chỉ tab Mặt bằng, `openSiteMap()` trong `studio.js` nạp SDK khi mở tab; cấu hình ở `window.STUDIO_MAP`. Ô nhập giữ dữ liệu, bản đồ vẽ theo ô nhập (`syncSites`).

**Chính sách:** `/terms`, `/privacy`, `/refund` ở `policies.py` và `templates/policies/`; đổi nội dung thì đổi `ui.POLICY_VERSION`. Lưu thêm dữ liệu cá nhân, gọi thêm bên thứ ba hoặc đổi thời hạn lưu thì phải sửa `/privacy` cùng lúc. Bảng mới gắn với người dùng cần `ON DELETE CASCADE` để xóa tài khoản xóa hết. Chân trang (`partials/footer.html`) nằm trong `base.html`; trang bản đồ và Studio tự đặt chỗ riêng.

**Tiêu đề bảo mật:** `frontend/app/security.py`. Trang gọi thêm máy chủ ngoài thì khai vào `csp()` và `/privacy`; thẻ `<script>` viết trong trang phải có `nonce="{{ request.state.csp_nonce }}"`; không dùng `onclick=` trong HTML, `hx-on` hay `hx-vals='js:…'`.

**Dự án đã lưu:** `projects.content` là JSON có `kind` (`map` | `sites` | `grid`), cấu trúc ở `schemas/project.py`; chỉ lưu lựa chọn, không lưu kết quả tính. Thêm lựa chọn mới ở tab Vị trí thì thêm trường (có giá trị mặc định) vào `MapPlan` và `PROJECT_FIELDS` trong `map.js`. Mở bằng `/?project=<id>` hoặc `/studio?project=<id>`.

Có bốn loại điểm khác nhau, đừng gộp: điểm tab Xếp hạng (theo xã/phường, 30/25/20 quy về 100%, min-max), điểm lưới 250 m Cầu Giấy (60% hút khách, 40% ít cạnh tranh, chia cho giá trị lớn nhất), điểm gợi ý địa điểm (chỉ so trong một phường), chỉ số nhu cầu trong Studio.

## Quy ước code

- **Chia lớp (backend):** endpoint chỉ nhận/trả dữ liệu và gọi `services/`; mã mới đặt SQL trong `repositories/`. Một số endpoint và service cũ còn gọi SQL hoặc khai báo Pydantic trực tiếp: giữ nguyên, không tách lại nếu không được yêu cầu.
- **Frontend chỉ hiển thị:** mọi số liệu lấy qua `api_client.py`. Cần thêm dữ liệu cho giao diện thì thêm/mở rộng endpoint ở backend (kèm schema), không chép hằng số nghiệp vụ sang frontend. Thêm endpoint mới thì thêm hàm tương ứng trong `BackendClient` (dịch vụ phân tích dùng chung `analyze()`) và backend giả trong `frontend/tests/unit/test_routes.py`; nếu trình duyệt gọi thẳng thì thêm vào danh sách proxy.
- **Giao diện:** Python + Jinja2 + HTMX. Không thêm framework JS, không thêm file JS ngoài 12 tệp hiện có. `map.js` chỉ lo bản đồ, không chứa nghiệp vụ (không tính điểm, không đếm). Cập nhật tại chỗ dùng HTMX + `partials/`.
- **WeMap GL JS** (`wemap-gl-js@0.0.4`, API kiểu Mapbox GL, biến toàn cục `wemapgl`) và **HTMX** (`2.0.4`) nạp từ unpkg với phiên bản cố định + SRI trong `base.html` và `map.html` (WeMap chỉ khi có token). Phiên bản và hash SRI của WeMap ở `ui.WEMAP_SDK`, `ui.WEMAP_SRI`; đổi phiên bản thì tính lại hash.
- **Bản đồ:** source/layer thêm trong `ensureLayers()` hoặc `ensureSiteLayers()` sau sự kiện `style.load` (để còn sau khi đổi nền bằng ô chọn `#wemap-style`). Popup dùng `setDOMContent`, không dùng `setHTML` (tên quán từ dữ liệu mở). Tọa độ luôn `[kinh độ, vĩ độ]`.
- **Schema chỉ đổi qua migration mới** trong `backend/alembic/versions/` (viết tay, `op.execute` từng câu; có `downgrade`). Không dùng autogenerate, không sửa migration đã có.
- **Đo khoảng cách/diện tích bằng `::geography`** để ra mét. Có chỉ mục GIST trên mọi cột `geom`.
- Hiển thị số theo kiểu Việt Nam: filter `fmt` trong Jinja2, `Intl.NumberFormat("vi-VN")` trong `map.js`. Thiếu dữ liệu ghi "chưa có dữ liệu", không hiện 0.
- Python 3.12, có type hint (mypy: backend chạy cho `app` và `pipelines`, frontend cho `app`). ruff: line-length 110. Thêm thư viện thì sửa `pyproject.toml` của đúng ứng dụng rồi `uv lock` trong thư mục đó.

## Lệnh

Trong Docker (cách chính, Windows không cần `make`):

```bash
docker compose up -d --build                             # db + backend (tự alembic upgrade head) + frontend
docker compose exec backend alembic upgrade head
docker compose exec backend ruff check . && docker compose exec frontend ruff check .
docker compose exec backend mypy --cache-dir=/tmp/mypy && docker compose exec frontend mypy --cache-dir=/tmp/mypy
docker compose exec db createdb -U vmm vmm_test          # một lần
docker compose exec -e TEST_DATABASE_URL=postgresql://vmm:vmm@db:5432/vmm_test backend pytest
docker compose exec frontend pytest -m "not backend"
```

Nạp dữ liệu Hà Nội (cần gói dữ liệu nội bộ trong `data/`, không có trên GitHub). Thứ tự: `pipelines.admin --apply` → `hanoi_import` → `companies` → `candidates` → `company_map` (thêm `--extension` cho lớp E) → `company_guides` → `company_references` → `secondary`. Lệnh đầy đủ kèm tham số ở [research-hanoi.md](docs/research-hanoi.md#tái-lập-và-nghiệm-thu). Kiểm tra sau khi nạp: `docker compose exec backend python -m tests.accept_hanoi`.

**Không chạy `pipelines.run osm` trên database chính.** Đó là luồng cũ: mặc định `admin_level=8` sai với Hà Nội (cấp xã/phường là 6), và nó ghi ranh giới OSM vào chung bảng với địa giới chính thức, sau đó `pipelines.admin` sẽ từ chối nạp. `seed-demo` cũng chỉ dùng cho database thử.

Trên máy (cần uv; chạy trong từng thư mục `backend/`, `frontend/`, mỗi bên một `.venv`):
- backend: `uv sync`, `uv run pytest tests/unit`, `TEST_DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test uv run pytest` (db publish ở cổng **5433**).
- frontend với backend thật: trong `backend/` chạy `TEST_DATABASE_URL=... uv run python -m tests.seed` rồi `DATABASE_URL=<vmm_test> uv run uvicorn app.main:app --port 8001`; trong `frontend/` chạy `uv run playwright install chromium` (một lần) và `TEST_BACKEND_URL=http://127.0.0.1:8001 uv run pytest`.
- `Makefile` có lệnh tắt: `make up | test | e2e | lint | typecheck`. Không dùng `make seed` và `make demo` trên database chính: chúng gọi `pipelines.run osm` và `seed-demo`.

Sau khi sửa code: chạy ruff, mypy và pytest của ứng dụng liên quan trước khi báo xong. Đổi giao diện thì chạy thêm test frontend với backend thật (gồm e2e).

## Test

- Backend: `TEST_DATABASE_URL` phải trỏ tới database **riêng** (`vmm_test`): `tests/seed.py` (fixture `db_url` gọi) chạy `alembic downgrade base` → `upgrade head` rồi nạp `tests/fixtures/test_areas.geojson`, tức là xóa sạch database đó. Không đặt biến thì test `db` tự bỏ qua.
- Frontend: unit test thay backend bằng `httpx.MockTransport` (override `get_api`). Test đánh dấu `backend` (integration, e2e) cần `TEST_BACKEND_URL` trỏ tới backend đang chạy trên DB đã seed; không đặt thì tự bỏ qua.
- Test chạy với `WEMAP_ACCESS_TOKEN=""`: trang dùng bản đồ nội bộ, không nạp SDK WeMap. Vì vậy e2e kiểm tra HTMX và bản đồ nội bộ; phần bản đồ WeMap phải thử tay với token thật, bằng Chrome có cửa sổ.
- `tests/conftest.py` ở cả hai ứng dụng tắt việc đọc `.env` của máy, nên test không dùng token hay khóa thật.
- Thêm dữ liệu mẫu thì sửa `backend/tests/fixtures/test_areas.geojson` và cập nhật số đếm trong `backend/tests/integration/` và `frontend/tests/integration/`, `frontend/tests/e2e/`.

## Bẫy đã gặp

- **`backend/alembic.ini` phải chỉ chứa ký tự ASCII:** trên Windows Alembic đọc file theo bảng mã hệ thống (cp1252), chữ tiếng Việt làm lỗi mọi lệnh Alembic và toàn bộ test DB.
- Thư mục `alembic/` trùng tên thư viện: đã khai báo `known-third-party = ["alembic"]` cho ruff isort.
- Database tạo từ `db/init.sql` cũ (trước Giai đoạn 0) không có bảng `alembic_version` → migration báo bảng đã tồn tại. Cách xử lý: `docker compose down -v` rồi nạp lại dữ liệu.
- Docker Desktop trên Windows không báo sự kiện đổi file qua bind mount: compose đặt `WATCHFILES_FORCE_POLLING=true` cho `uvicorn --reload`.
- Cổng 8000 có thể bị dự án khác trên máy chiếm; đặt `BACKEND_PORT` (và `FRONTEND_PORT` nếu cần) trong `.env` thay vì dừng container của dự án khác.
- Console Windows dùng bảng mã cp125x: script in tiếng Việt ra màn hình phải `sys.stdout.reconfigure(encoding="utf-8")` (xem `backend/tests/seed.py`).
- HTMX 2 không thay nội dung khi phản hồi 4xx/5xx: lỗi backend trả về mảnh HTMX với mã 200 (xem `frontend/app/main.py`). Trang mở trực tiếp thì dùng `error.html` (`wants_page`); API, `/ui/*` và tệp tĩnh giữ JSON.
- WeMap GL JS 0.0.4 không có hàm tên `reverseGeocode`; tra ngược địa chỉ dùng `weGeoCoderProvider(...).reverse([lng, lat], …)`.
- Route API v2 của WeMap chỉ nhận `profile=car` (thử 25/12/2026); `foot`, `motorcycle` trả 400 "Available profiles: [car]" dù tài liệu WeMap có ghi. Đi bộ và xe máy dùng mạng OSM nội bộ.
- `WeGeocoder` tự gọi WeMap ở mỗi cú bấm lên bản đồ, mở thẻ che bản đồ và phóng sát: hàm `click` trong `map.js` ẩn nó ở mọi cú bấm, tra địa chỉ chỉ qua ô tìm. Chế độ chấm điểm hoặc vẽ mới phải nằm trong `busy()` và gọi `syncGeocoder()`.
- Chrome headless bị WeMap chặn (403, lỗi CORS), không phải lỗi token hay code. Kiểm tra bằng Chrome có cửa sổ; không giả mạo user agent.
- Không ghi lỗi gốc của WeMap ra trang, console hay log: URL trong lỗi có thể chứa token.
- `mypy` trong Docker trên Windows báo "Bus error" khi ghi cache vào thư mục gắn từ máy: thêm `--cache-dir=/tmp/mypy`.
- Chuẩn hóa min-max với ít khu vực luôn đẩy giá trị về 0 và 1; viết test xếp hạng cần ít nhất 3 khu.
