# VietMarket Map

[Nhu cầu khách hàng](docs/customer-study.md) · [Studio](http://127.0.0.1:18080/studio#demand) · [Tọa độ đã duyệt](http://127.0.0.1:18080/?map=offline&companies=off&layer=approved)

Bản nộp Anh/190–198 mặc định dùng **WeMap GL JS với nền dữ liệu nội bộ**. Lần dựng đầu cần mạng để cài thư viện. Sau khi dựng có thể ngắt Internet, mở [bản đồ](http://127.0.0.1:18080/) hoặc [8.634 hồ sơ kết hợp](http://127.0.0.1:18080/?map=offline&companies=off&layer=coverage). Chỉ dùng map=local khi cần dự phòng SVG.

**Bản chấm Hà Nội** · [Khởi chạy với dữ liệu nội bộ](docs/submission.md) · [Demo](docs/user-guide.md) · [Nghiên cứu cà phê](docs/coffee-study.md) · [Mô hình kinh doanh](docs/business-model.md). Dùng cổng 18080 cho bản chấm, 8080 cho bản phát triển.

[![CI](https://github.com/PhamDucc/VietMarket-Map/actions/workflows/ci.yml/badge.svg)](https://github.com/PhamDucc/VietMarket-Map/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![PostGIS 16-3.4](https://img.shields.io/badge/PostGIS-16--3.4-336791)

Hệ thống giúp chọn khu vực đáng khảo sát để mở cửa hàng, hiển thị trên bản đồ số **WeMap**. Đây là đồ án nhóm 4 môn Các hệ thống Thương mại điện tử.

- **Phạm vi thí điểm:** đồ uống mang đi tại phường Cầu Giấy, Hà Nội. Toàn quốc chỉ ở cấp tỉnh.
- [Độ phủ doanh nghiệp Hà Nội và rà soát theo hai đề bài](docs/company-coverage-review.md) mô tả lớp 8.331 hồ sơ, quy tắc ghép và cách kiểm tra dữ liệu nội bộ.
- **Hai đợt bổ sung Hà Nội:** [nạp dữ liệu nội bộ và kiểm thử 12 lớp thị trường](docs/market-expansion.md). Các gói dữ liệu và khóa không lưu trên Git.
- **Kế hoạch và tiến độ:** [PLAN.md](PLAN.md) · [docs/reports/mapping-bao-cao.md](docs/reports/mapping-bao-cao.md)

> Điểm cơ hội là **công thức thử nghiệm, chưa được xác thực**. Điểm dùng để gợi ý nơi nên khảo sát tiếp, không thay cho khảo sát thực địa.

## Mục lục

- [Tính năng](#tính-năng)
- [Kiến trúc](#kiến-trúc)
- [Yêu cầu hệ thống](#yêu-cầu-hệ-thống)
- [Cài đặt nhanh](#cài-đặt-nhanh)
- [Cấu hình](#cấu-hình)
- [Nạp dữ liệu](#nạp-dữ-liệu)
- [Phát triển](#phát-triển)
- [Kiểm thử](#kiểm-thử)
- [API](#api)
- [Triển khai](#triển-khai)
- [Xử lý sự cố](#xử-lý-sự-cố)
- [Đóng góp](#đóng-góp)
- [Nguồn dữ liệu và ghi công](#nguồn-dữ-liệu-và-ghi-công)

## Tính năng

| Nhóm | Chức năng |
| --- | --- |
| Bản đồ | Bản đồ nền WeMap, đổi kiểu bản đồ, tô màu xã/phường theo dân số, mật độ quán cà phê, mật độ trường/văn phòng/giao thông; chỉnh độ trong suốt; bật/tắt lớp điểm; chú giải |
| Tìm kiếm | Tìm địa bàn theo tên, gõ có hoặc không dấu, hoặc theo mã địa bàn; WeGeocoder tìm địa chỉ |
| Hồ sơ khu vực | Số liệu của địa bàn đang chọn, nhãn trạng thái dữ liệu (quan sát / ước tính / khảo sát / demo), nguồn, ghi chú dữ liệu thiếu |
| Xếp hạng | Điểm cơ hội theo trọng số người dùng chỉnh; giải thích "Vì sao?"; độ tin cậy; so sánh tối đa 5 khu vực |
| Vùng khảo sát | Vẽ đa giác trên bản đồ, đếm điểm theo loại và ước tính dân số trong vùng (PostGIS) |
| Dữ liệu | Pipeline nạp ranh giới và điểm quan tâm từ OpenStreetMap, dân số ước tính từ WorldPop, số công bố từ CSV |

**Tài khoản và gói:** đăng ký tại `/register`, xem gói tại `/pricing`. Gói Miễn phí có 5 lượt gợi ý địa điểm và vùng phục vụ mỗi ngày; đổi trọng số, so sánh mặt bằng và xuất tệp cần gói Pro. Dự án lưu ở tab Vị trí, mở lại ở `/projects`; gói Miễn phí lưu 1 dự án. Mua Pro qua VNPay sandbox: điền `VNPAY_TMN_CODE` và `VNPAY_HASH_SECRET` trong `.env`, chạy `docker compose up -d`, dùng thẻ thử của VNPay (không trừ tiền thật). Chưa có khóa thì cấp Pro để thử: `docker compose exec backend python -m pipelines.grant_plan <email> --days 30`. Đặt `PLANS_ENFORCED=false` trong `.env` để mở toàn bộ, ví dụ khi chạy script nghiệm thu giao diện.

Việc còn lại: [docs/viec-can-lam.md](docs/viec-can-lam.md), [PLAN.md](PLAN.md).

## Kiến trúc

Hệ thống gồm hai ứng dụng Python chạy riêng và một cơ sở dữ liệu, điều phối bằng Docker Compose:

```text
 Trình duyệt ──► frontend (cổng 8080) ──HTTP JSON──► backend (cổng 8000) ──► PostgreSQL/PostGIS
                 Jinja2 + HTMX + JS                  FastAPI /api/v1          ▲
                 (WeMap GL JS)                       services, repositories    │
                                                     pipelines, Alembic ───────┘
```

| Thành phần | Vai trò | Công nghệ |
| --- | --- | --- |
| `backend/` | JSON API `/api/v1`, toàn bộ nghiệp vụ và SQL, migration, pipeline nạp dữ liệu | FastAPI, psycopg 3, PostGIS, Alembic |
| `frontend/` | Render giao diện; lấy mọi số liệu từ backend; chuyển tiếp `/api/v1` cho bản đồ | FastAPI, Jinja2, HTMX 2.0.4, WeMap GL JS 0.0.4 |
| `db` | Lưu ranh giới, điểm quan tâm, chỉ số, view tổng hợp | PostgreSQL 16 + PostGIS 3.4 |

Một số điểm thiết kế:

- **Frontend chỉ hiển thị.** Frontend không truy cập database và không tính điểm, nên số trên giao diện luôn khớp với JSON API.
- **Trình duyệt chỉ gọi frontend.** Frontend chuyển tiếp các yêu cầu GeoJSON sang backend, nên không cần cấu hình CORS.
- **JavaScript thuần, không framework**, nằm trong `frontend/app/static/js/`. JavaScript điều khiển bản đồ và trang Phân tích; điểm số do backend tính.

Chi tiết luồng dữ liệu: [docs/architecture.md](docs/architecture.md).

### Cấu trúc thư mục

```text
backend/                    JSON API + dữ liệu
  app/
    api/v1/endpoints/       meta, regions, pois, search, survey, scoring
    services/               nghiệp vụ: điểm cơ hội, hồ sơ, đếm trong vùng
    repositories/           SQL PostGIS
    schemas/                Pydantic vào/ra
    core/, db/              cấu hình, logging, pool kết nối
  pipelines/                extract → transform → load; run.py là CLI
  alembic/versions/         migration viết tay
  tests/                    unit/, integration/, fixtures/, seed.py
  pyproject.toml, uv.lock, Dockerfile
frontend/                   Giao diện
  app/
    api_client.py           gọi backend (httpx)
    routes.py               trang "/", mảnh HTMX /ui/*, proxy /api/v1
    templates/              base.html, map.html, partials/
    static/                 css/, js/
  tests/                    unit/, integration/, e2e/
  pyproject.toml, uv.lock, Dockerfile
data/                       raw/, processed/ (không commit)
docs/                       kiến trúc, nguồn dữ liệu, báo cáo
docker-compose.yml          db + backend + frontend
Makefile                    lệnh tắt
```

## Yêu cầu hệ thống

| Công cụ | Phiên bản | Ghi chú |
| --- | --- | --- |
| Docker Desktop (hoặc Docker Engine + Compose v2) | mới | Cách chạy chính |
| Git | bất kỳ | |
| WeMap Access Token | Tùy chọn | [Hướng dẫn SDK](https://docs.wemap.asia/vi/web-sdk). Để trống để dùng bản đồ nội bộ, gồm địa giới, đường ngõ, doanh nghiệp và POI. |
| Python 3.12 + [uv](https://docs.astral.sh/uv/) 0.5.11 | tùy chọn | Chỉ cần khi phát triển hoặc chạy test ngoài Docker |

## Cài đặt nhanh

```bash
git clone https://github.com/PhamDucc/VietMarket-Map.git
cd VietMarket-Map
cp .env.example .env          # Windows: copy .env.example .env
# mở .env, điền WEMAP_ACCESS_TOKEN=... (không dấu nháy, không khoảng trắng)
docker compose up -d --build
```

Lần đầu mất vài phút. Backend tự chạy `alembic upgrade head` trước khi bật. Kiểm tra bằng `docker compose ps`: ba dịch vụ `db`, `backend`, `frontend` đều phải ở trạng thái running.

| Địa chỉ | Nội dung |
| --- | --- |
| <http://localhost:8080> | Giao diện |
| <http://localhost:8000/docs> | Tài liệu API (Swagger) |
| <http://localhost:8000/health> | Kiểm tra backend và kết nối database |

Lúc này database còn trống. Tiếp tục ở mục [Nạp dữ liệu](#nạp-dữ-liệu).

## Cấu hình

Mọi cấu hình đọc từ biến môi trường hoặc tệp `.env` ở gốc repo. Repo chỉ có `.env.example` với giá trị để trống; **không commit `.env`**.

| Biến | Dùng bởi | Mặc định | Ý nghĩa |
| --- | --- | --- | --- |
| `WEMAP_ACCESS_TOKEN` | frontend | trống | Token WeMap. Token chạy trong trình duyệt nên phải giới hạn theo tên miền ở phía WeMap |
| `BACKEND_PORT` | compose | `8000` | Cổng backend trên máy |
| `FRONTEND_PORT` | compose | `8080` | Cổng frontend trên máy |
| `CONTACT_EMAIL` | frontend | trống | Email chung của nhóm, hiện công khai ở chân trang và trang chính sách |
| `BBOX` | backend (pipeline) | `20.93,105.72,21.06,105.88` | Khung nạp dữ liệu `south,west,north,east` |
| `ADMIN_LEVEL` | backend (pipeline) | `8` | Cấp hành chính xã/phường trong OSM |
| `DATABASE_URL` | backend | `postgresql://vmm:vmm@localhost:5433/vmm` | Chỉ cần đặt khi chạy ngoài Docker |
| `BACKEND_URL` | frontend | `http://localhost:8000` | Chỉ cần đặt khi chạy ngoài Docker |
| `DATA_DIR` | backend | `data/` ở gốc repo | Thư mục chứa dữ liệu thô; trong Docker là `/data` |
| `LOG_LEVEL` | cả hai | `INFO` | Mức log |

Quản lý token trong nhóm: chia sẻ qua kênh riêng, không dán vào chat chung, issue hay báo cáo. Nếu token bị lộ, báo WeMap thu hồi và xin token mới.

## Nạp dữ liệu

Mọi pipeline chạy trong container backend theo dạng `python -m pipelines.run <nguồn>`. Mỗi bản ghi được gắn nguồn và trạng thái (`observed`, `modeled`, `survey`, `demo`).

### 1. Ranh giới xã/phường và điểm quan tâm (OpenStreetMap)

```bash
docker compose exec backend python -m pipelines.run osm --probe   # xem các cấp hành chính trong BBOX
docker compose exec backend python -m pipelines.run osm
```

- Cấp xã/phường không phải 8: đặt `ADMIN_LEVEL` trong `.env`, hoặc thêm `--admin-level N` vào lệnh.
- Overpass quá tải: chờ vài phút rồi chạy lại, hoặc thu nhỏ `BBOX`.

### 2. Dân số ước tính (WorldPop, phủ đủ mọi phường)

Tải [tệp GeoTIFF](https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/VNM/v1/100m/constrained/vnm_pop_2025_CN_100m_R2025A_v1.tif) (~72 MB) vào `data/raw/`, rồi chạy:

```bash
docker compose exec backend python -m pipelines.run worldpop
```

Số này hiện nhãn **"Ước tính"** trên giao diện.

### 3. Dân số công bố (nếu có nguồn thật; được ưu tiên hơn WorldPop)

```bash
docker compose exec backend python -m pipelines.run population-template
# mở data/population_template.csv, điền population, period, source_note (ghi rõ nguồn), lưu CSV UTF-8
docker compose exec backend python -m pipelines.run population
```

Không điền số đoán.

### Dữ liệu demo (chỉ để thử giao diện)

```bash
docker compose exec backend python -m pipelines.run seed-demo
```

Số trong dữ liệu demo là ngẫu nhiên, và giao diện hiện banner đỏ "DỮ LIỆU DEMO". Không dùng ảnh chụp khi còn banner này.

Đánh giá từng nguồn (độ phủ, giấy phép, hạn chế): [docs/data-sources.md](docs/data-sources.md).

## Phát triển

### Quy ước

- **Python cho mọi thứ.** Giao diện dùng Jinja2 + HTMX (`frontend/app/templates/partials/`). Không thêm framework JS hay tệp JS mới.
- **Chia lớp trong backend:** endpoint nhận/trả theo `schemas/` → nghiệp vụ trong `services/` → SQL trong `repositories/`.
- **Frontend lấy dữ liệu qua `api_client.py`.** Cần thêm dữ liệu cho giao diện thì mở rộng endpoint ở backend, không chép công thức sang frontend.
- **Schema chỉ đổi qua migration mới** trong `backend/alembic/versions/`: viết tay, có `downgrade`, không sửa migration đã có.
- **Thêm thư viện:** sửa `pyproject.toml` của đúng ứng dụng, rồi chạy `uv lock` trong thư mục đó.
- **Chất lượng mã:** ruff (lint + định dạng, line-length 110) và mypy. Pre-commit tự chạy ruff trước mỗi commit.

### Chạy ngoài Docker

Mỗi ứng dụng có môi trường ảo riêng. Database vẫn chạy trong Docker và được publish ở cổng **5433**.

```bash
docker compose up -d db

cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000

# terminal khác
cd frontend
uv sync
uv run uvicorn app.main:app --reload --port 8080
```

Cài hook pre-commit (một lần): `cd backend && uv run pre-commit install`.

### Lệnh tắt (Makefile)

Cần `make` (Mac/Linux, hoặc Git Bash có cài make). Trên Windows không có `make` thì chạy trực tiếp các lệnh trong [Makefile](Makefile).

| Lệnh | Việc |
| --- | --- |
| `make up` / `make down` / `make logs` | Bật, tắt, xem log |
| `make migrate` | Áp dụng migration mới nhất |
| `make seed` / `make worldpop` / `make demo` | Nạp OSM / WorldPop / dữ liệu demo |
| `make test` | Test backend (DB test riêng) + unit test frontend, trong Docker |
| `make e2e` | Test frontend với backend thật + Playwright, chạy trên máy |
| `make lint` / `make format` / `make typecheck` | ruff, mypy cho cả hai ứng dụng |

## Kiểm thử

| Bộ test | Vị trí | Cần gì |
| --- | --- | --- |
| Unit backend | `backend/tests/unit/` | Không cần database |
| Integration backend | `backend/tests/integration/` | `TEST_DATABASE_URL` trỏ tới database **riêng** `vmm_test` |
| Unit frontend | `frontend/tests/unit/` | Không cần backend (dùng backend giả) |
| Integration + e2e frontend | `frontend/tests/integration/`, `frontend/tests/e2e/` | `TEST_BACKEND_URL` trỏ tới backend đang chạy trên dữ liệu mẫu; Chromium cho Playwright |

> Database test bị **xóa sạch và nạp lại** dữ liệu mẫu tổng hợp (`backend/tests/fixtures/test_areas.geojson`) mỗi lần chạy. Không trỏ `TEST_DATABASE_URL` vào database thật.

Chạy trong Docker:

```bash
docker compose exec db createdb -U vmm vmm_test        # một lần
docker compose exec -e TEST_DATABASE_URL=postgresql://vmm:vmm@db:5432/vmm_test backend pytest
docker compose exec frontend pytest -m "not backend"
```

Chạy đầy đủ trên máy, gồm cả Playwright:

```bash
cd backend
TEST_DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test uv run pytest
TEST_DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test uv run python -m tests.seed
DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test uv run uvicorn app.main:app --port 8001

# terminal khác
cd frontend
uv run playwright install chromium                     # một lần
TEST_BACKEND_URL=http://127.0.0.1:8001 uv run pytest
```

CI chạy không cần token. Trên bộ Hà Nội đầy đủ, xem [hướng dẫn kiểm tra SDK không dùng quota](docs/handoff-person-1.md) để thử đổi nền, đổi phường và phục hồi sau lỗi. Việc kiểm tra quyền truy cập dịch vụ thật cần khóa do chủ tài khoản cấp.

**CI** ([.github/workflows/ci.yml](.github/workflows/ci.yml)) chạy cho mỗi pull request và mỗi lần push lên `main`:

- job `backend`: ruff, mypy, pytest với PostGIS;
- job `frontend`: ruff, mypy, unit test, rồi bật backend trên dữ liệu mẫu để chạy integration và Playwright.

## API

Backend phục vụ tại `/api/v1`. Tài liệu đầy đủ nằm ở `/docs` của backend.

| Phương thức | Endpoint | Mô tả |
| --- | --- | --- |
| GET | `/api/v1/meta` | Số liệu tổng quát, nguồn, trọng số mặc định và nhãn |
| GET | `/api/v1/regions?level=&parent=` | GeoJSON ranh giới kèm chỉ số để tô màu |
| GET | `/api/v1/regions/{geo_code}/profile` | Hồ sơ một địa bàn, ghi chú dữ liệu thiếu, nguồn |
| GET | `/api/v1/pois?bbox=w,s,e,n&category=cafe,transit&limit=` | Điểm quan tâm trong khung nhìn (GeoJSON) |
| GET | `/api/v1/search/places?q=&limit=` | Tìm địa bàn theo tên (có/không dấu) hoặc mã |
| POST | `/api/v1/survey/count` | Đếm điểm và dân số ước tính trong đa giác |
| POST | `/api/v1/scoring/rank` | Điểm cơ hội theo trọng số, kèm giải thích và độ tin cậy |
| GET | `/health` | Kiểm tra backend và database |

Ví dụ:

```bash
curl "http://localhost:8000/api/v1/search/places?q=cau%20giay"
curl -X POST http://localhost:8000/api/v1/scoring/rank \
     -H "Content-Type: application/json" \
     -d '{"weights": {"size": 30, "access": 25, "demand": 25, "competition": 20}}'
```

## Triển khai

Đưa lên Vercel và Neon: làm theo [docs/deploy-vercel.md](docs/deploy-vercel.md). Các bước dưới đây dành cho máy chủ riêng.

`docker-compose.yml` hiện phục vụ **phát triển**: dùng `uvicorn --reload` và gắn mã nguồn từ máy vào container. Khi đưa lên máy chủ thật, cần:

1. Build image từ `backend/Dockerfile` và `frontend/Dockerfile`. CMD mặc định của các image này không dùng `--reload`, và backend tự chạy migration khi khởi động.
2. Bỏ bind mount mã nguồn và biến `WATCHFILES_FORCE_POLLING`.
3. Đổi mật khẩu database mặc định (`vmm/vmm`) và không publish cổng 5433 ra ngoài.
4. Chỉ mở frontend ra Internet, qua reverse proxy có HTTPS. Backend nằm trong mạng nội bộ; frontend gọi backend qua `BACKEND_URL`.
5. Giới hạn token WeMap theo tên miền triển khai.
6. Sao lưu volume `db_data` định kỳ.

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
| --- | --- |
| Trang báo "Chưa có token WeMap" hoặc bản đồ lỗi 401 | Kiểm tra `WEMAP_ACCESS_TOKEN` trong `.env`, rồi chạy `docker compose up -d --force-recreate frontend` |
| WeMap từ chối truy cập (403) | Mở [bản đồ nội bộ](http://127.0.0.1:8080/?map=local) để làm việc. Nhờ chủ khóa kiểm tra quyền Web SDK, Vector Styles và Vector Tiles cho địa chỉ trang đang dùng. 403 riêng lẻ chưa xác nhận nguyên nhân hoặc quota. |
| WeMap giới hạn truy cập (429) | Dừng truy vấn trực tuyến, dùng chế độ nội bộ và đối chiếu hạn mức với chủ tài khoản. |
| Trang báo "Không kết nối được backend" | Xem `docker compose logs backend`. Thường do backend đang chạy migration hoặc db chưa sẵn sàng; đợi 20 giây rồi tải lại |
| Trang báo "Chưa có dữ liệu địa bàn" | Chưa nạp dữ liệu, xem mục [Nạp dữ liệu](#nạp-dữ-liệu) |
| Migration báo bảng đã tồn tại | Database được tạo từ bản cũ, trước khi dùng Alembic. Chạy `docker compose down -v` (**xóa dữ liệu**), `docker compose up -d --build`, rồi nạp lại dữ liệu |
| Cổng 8000/8080 bị chiếm | Đặt `BACKEND_PORT` / `FRONTEND_PORT` trong `.env`. Cổng 5433 thì đổi trong `docker-compose.yml` |
| Sửa mã nhưng container không tự nạp lại (Windows) | Compose đã đặt `WATCHFILES_FORCE_POLLING=true`. Nếu vẫn không được, chạy `docker compose restart backend frontend` |
| Mọi lệnh Alembic lỗi `UnicodeDecodeError` (Windows) | `backend/alembic.ini` phải chỉ chứa ký tự ASCII, không ghi chú tiếng Việt |
| Chưa nạp dân số | Bình thường. Điểm xếp hạng thiếu thành phần quy mô và độ tin cậy giảm tương ứng |

## Đóng góp

1. Nhánh `main` được bảo vệ. Tạo nhánh `feature/<việc>` hoặc `fix/<lỗi>` từ `main`.
2. Commit theo [Conventional Commits](https://www.conventionalcommits.org/) bằng tiếng Việt, ví dụ `feat: thêm lớp lưới 250 m`, `fix: sửa đếm điểm trong vùng`.
3. Trước khi mở PR, chạy `make lint`, `make typecheck`, `make test`. Nếu đổi giao diện, chạy thêm `make e2e`.
4. Mở pull request theo [mẫu](.github/pull_request_template.md). PR được gộp khi CI xanh và có ít nhất một người duyệt.
5. Xong một mục trong kế hoạch thì cập nhật [PLAN.md](PLAN.md) và [docs/reports/mapping-bao-cao.md](docs/reports/mapping-bao-cao.md).

**Không commit:** `.env`, token, `data/raw/`, `data/processed/`. Mọi số liệu đưa vào báo cáo phải có bằng chứng từ lần chạy thật.

## Nguồn dữ liệu và ghi công

- Bản đồ nền và SDK © [WeMap](https://wemap.asia).
- Ranh giới hành chính và điểm quan tâm © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), giấy phép ODbL 1.0.
- Dân số ước tính: [WorldPop](https://www.worldpop.org), giấy phép CC BY 4.0.

Dữ liệu OSM có thể thiếu hoặc lệch so với thực tế, và dân số WorldPop là số ước tính từ mô hình. Mức độ sai lệch đã đo được ghi trong [docs/data-sources.md](docs/data-sources.md).
