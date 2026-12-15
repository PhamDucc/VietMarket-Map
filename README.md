# VietMarket Map

[![CI](https://github.com/PhamDucc/VieMarket-Map/actions/workflows/ci.yml/badge.svg)](https://github.com/PhamDucc/VieMarket-Map/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![PostGIS 16-3.4](https://img.shields.io/badge/PostGIS-16--3.4-336791)

Hệ thống giúp chọn khu vực đáng khảo sát để mở cửa hàng, hiển thị trên bản đồ số **WeMap**. Đây là đồ án nhóm 4 môn Các hệ thống Thương mại điện tử.

- **Phạm vi thí điểm:** đồ uống mang đi tại phường Cầu Giấy, Hà Nội. Toàn quốc chỉ ở cấp tỉnh.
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

Các tính năng của tuần 4–5 (lưới 250 m, phân tích vị trí, đăng nhập, lưu dự án, xuất PDF) được theo dõi trong [PLAN.md](PLAN.md).

## Kiến trúc

Hệ thống gồm hai ứng dụng Python chạy riêng và một cơ sở dữ liệu, điều phối bằng Docker Compose:

```text
 Trình duyệt ──► frontend (cổng 8080) ──HTTP JSON──► backend (cổng 8000) ──► PostgreSQL/PostGIS
                 Jinja2 + HTMX + map.js              FastAPI /api/v1          ▲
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
- **JavaScript duy nhất** là `frontend/app/static/js/map.js`. Tệp này chỉ điều khiển bản đồ, không chứa nghiệp vụ.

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
    static/                 css/app.css, js/map.js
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
| WeMap Access Token | | Xin tại <https://docs.wemap.asia/vi/web-sdk>. Thiếu token thì bản đồ không hiện, các bảng bên vẫn dùng được |
| Python 3.12 + [uv](https://docs.astral.sh/uv/) 0.5.11 | tùy chọn | Chỉ cần khi phát triển hoặc chạy test ngoài Docker |

## Cài đặt nhanh

```bash
git clone https://github.com/PhamDucc/VieMarket-Map.git
cd VieMarket-Map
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
| `WARD_CODE` | backend (pipeline) | `00166` | Mã phường Cầu Giấy đã đối chiếu catalog |
| `BBOX` | backend (pipeline) | envelope phường + đệm 800 m | Ghi đè khung tải `south,west,north,east`; không đổi phạm vi phân tích |
| `ADMIN_LEVEL` | backend (pipeline) | `6` | Cấp OSM của phường thí điểm; kiểm tra bằng `--probe` |
| `DATABASE_URL` | backend | `postgresql://vmm:vmm@localhost:5433/vmm` | Chỉ cần đặt khi chạy ngoài Docker |
| `BACKEND_URL` | frontend | `http://localhost:8000` | Chỉ cần đặt khi chạy ngoài Docker |
| `DATA_DIR` | backend | `data/` ở gốc repo | Thư mục chứa dữ liệu thô; trong Docker là `/data` |
| `LOG_LEVEL` | cả hai | `INFO` | Mức log |

Quản lý token trong nhóm: chia sẻ qua kênh riêng, không dán vào chat chung, issue hay báo cáo. Nếu token bị lộ, báo WeMap thu hồi và xin token mới.

## Nạp dữ liệu

Lưới 250 m: sau khi nạp catalog chuẩn hóa mã và ranh giới hành chính, dùng `python -m pipelines.run grid` để xem trước và `grid --apply` để ghi vào DB đang chọn. Lệnh xuất GeoJSON và dân số theo ô có cờ thiếu; xem bàn giao dựng lưới 250 m và dân số theo ô (tài liệu cục bộ). API lưới và giao diện được tích hợp riêng.

Đầu vào Q/A/C: chạy sau khi có lưới, dân số theo ô, POI và đường. Lệnh mặc định chỉ xem trước; đặt `DATABASE_URL` đúng DB cần nạp trước khi dùng `--apply`.

```powershell
docker compose exec backend python -m pipelines.run grid-indicators --ward-code 00166 --grid-version cg250-v1 --period 2025
docker compose exec backend python -m pipelines.run grid-indicators --ward-code 00166 --grid-version cg250-v1 --period 2025 --apply
# Phương án kiểm chứng riêng, không ghi đè kết quả gốc; có thể lặp các tùy chọn loại.
docker compose exec backend python -m pipelines.run grid-indicators --exclude-poi-id node/123 --exclude-brand "Tên thương hiệu" --out /data/processed/grid-indicators-excluded.json
```

Phương pháp `grid-inputs-rank-min-v1` lưu thành phần vào `grid_metrics` và bốn chỉ tiêu `q_raw/a_raw/c_raw/d_raw` vào `indicator_values`. Consumer phải chọn đúng `cell_id`, `grid_version`, `period` và nguồn `grid-inputs:<mã phường>:<phiên bản lưới>:grid-inputs-rank-min-v1`; đọc metadata cùng chỉ tiêu. Bản ghi dân số WorldPop vẫn giữ phương pháp riêng `worldpop-center-utm48-v1`.

Q kết hợp percentile dân số/trường/văn phòng theo trọng số 0,5/0,25/0,25 trên cùng tập ô đủ dữ liệu. A kết hợp hai khoảng cách gần nhất bằng trung bình của `400/(400+d)`; C cộng `1/(1+d/400)` cho quán cà phê trong 400 m. Đây là các giả thuyết thiết kế có phiên bản. Điểm đại diện được lấy từ lưới đã lưu; khoảng cách dùng geography theo mét. Tìm gần nhất tối đa 800 m, chỉ sáu loại đường chính và POI OSM; không phải khoảng cách đi bộ. Hàm `pipelines.load.grid_indicators.compute` cho phép loại OSM ID hoặc thương hiệu (khớp toàn bộ, bỏ khoảng trắng hai đầu và không phân biệt hoa/thường); chỉ C và tập đối thủ thay đổi.

Coverage chọn lần tải gần nhất của từng lớp cho phường; phải có trạng thái complete và hình phủ toàn vùng tìm kiếm. Thiếu coverage, dân số hoặc khoảng cách cần thiết thì chỉ tiêu tương ứng giữ NULL. Các số đếm tìm thấy vẫn được lưu để đối soát, chỉ có ý nghĩa đầy đủ khi cờ coverage tương ứng hợp lệ. Metadata lưu batch/thời điểm OSM, kỳ/phương pháp dân số, tham số và lý do thiếu. D luôn NULL, `sample_size=0`, `survey_status=not_collected`. Pipeline chưa tính S hoặc phân loại độ tin cậy; Ánh tích hợp phần đó riêng. Kết quả thử hiện có 82 ô, Q/A/C đều NULL do OSM partial.

Báo cáo thị trường: CLI đọc catalog trích thủ công đã đối chiếu trang PDF, không tự OCR hoặc tạo phiếu khảo sát. Bản nguồn phải ở `data/raw/market_reports/` và khớp SHA-256 trong `backend/pipelines/catalogs/market_reports_qandme_2026.json`.

```powershell
docker compose exec backend python -m pipelines.run market-reports
docker compose exec backend python -m pipelines.run market-reports --apply
```

Lệnh đầu chỉ xem trước/rollback; lệnh sau ghi vào DB đã chọn. Báo cáo làm sạch xuất ở `data/processed/market-insights-report.json`, giá trị thập phân xuất dạng chuỗi để giữ độ chính xác. Cần schema migration 0002 trở lên. Kiểm tra đúng `DATABASE_URL` trước khi ghi.

Thống kê thứ cấp lưu riêng trong `market_insights`, khóa theo nguồn/phiên bản/chỉ tiêu/phân nhóm/kỳ/phạm vi địa lý/đối tượng. Có đơn vị, trang PDF (đếm từ 1), URL, cỡ mẫu nghiên cứu, mẫu số, phương pháp và giới hạn; metadata ghi checksum PDF/catalog, ngày đối soát và tên chỉ tiêu. Nhập lại upsert, không cộng các mẫu nghiên cứu. Đổi PDF phải đối soát và dùng phiên bản mới; khi sửa catalog cùng PDF, các chỉ tiêu không còn trong catalog không tự bị xóa khỏi DB.

Đã nhập thử 8 chỉ tiêu Q&Me trên DB riêng: chi tiêu, quy mô nhóm, số món, nhóm món mua và khuyến mại. Nguồn mô tả hai thành phố/năm chuỗi, không đại diện riêng cho Cầu Giấy. `study_sample_size` tách khỏi số phiếu địa phương; `denominator` giữ NULL khi chưa rõ. Chi tiêu mỗi khách/lượt không phải giá mỗi ly hoặc mức sẵn lòng trả. Pipeline không ghi `indicator_values`/`grid_metrics`, không tạo dữ liệu D. API `GET /api/v1/survey/summary?geo_code=` đã có; giao diện khách hàng chờ Tùng tích hợp.

Mọi pipeline chạy trong container backend theo dạng `python -m pipelines.run <nguồn>`. Dữ liệu địa bàn được gắn nguồn và trạng thái (`observed`, `modeled`, `survey`, `demo`); metadata báo cáo thị trường dùng `secondary_report` và `local_survey=false`.

Thương hiệu POI: sau khi nạp POI, dùng bản Overpass JSON gốc để bổ sung tag thương hiệu trên các quán đã có trong phường và đệm 800 m. Mặc định chỉ xem trước; cần schema 0002 trở lên và `DATABASE_URL` đúng DB cần ghi.

```powershell
docker compose exec backend python -m pipelines.run brands
docker compose exec backend python -m pipelines.run brands --apply
```

Lệnh mặc định đọc `data/raw/osm/poi_cau_giay.json`; có thể truyền đường dẫn JSON làm đối số và đổi `--ward-code`, `--out`. Báo cáo xuất tại `data/processed/brands-report.json`. Pipeline `osm` cũng xử lý tag thương hiệu khi nạp POI mới. Lệnh `brands` chỉ cập nhật quán đã nạp, không thêm điểm, không đổi tọa độ hoặc trạng thái xác minh.

Phương pháp `osm-brand-tags-v1` chuẩn hóa Unicode/khoảng trắng từ tag `brand`, giữ mã `brand:wikidata` hợp lệ. Tag gốc, URL đối tượng OSM, thời điểm snapshot/cập nhật đối tượng và checksum raw được lưu dạng JSON trong cột text `pois.brand_source`. Không dùng ngày chạy pipeline làm ngày xác minh. Chỉ có mã Wikidata thì giữ `brand=null` và mã trong bằng chứng, không tự đặt tên. Tag nhiều thương hiệu hoặc mã lỗi không được tách/đoán thành chuỗi. Quán chỉ có tên giữ chưa xác định; không dùng mapping tên khi chưa có bằng chứng.

Nạp lại giữ ID, bằng chứng xác minh và thương hiệu có nguồn thủ công/khác. Thiếu tag không xóa metadata đã biết; nguồn OSM mới chỉ ghi đè dữ liệu cùng phương pháp khi snapshot mới hơn, còn snapshot cũ/cùng thời điểm nhưng mâu thuẫn được bảo toàn để đối soát. Chưa có bằng chứng kiểm tra thì vẫn `unverified`.

Trong báo cáo, `candidate_groups` ưu tiên nhóm theo mã Wikidata, nếu thiếu mã thì theo tag brand đã chuẩn hóa; đây là nhóm ứng viên từ tag cộng đồng, chưa chứng minh độc lập quan hệ chuỗi. Mỗi nhóm có `osm_ids`, `poi_ids` và các nhãn nguồn; quán closed/invalid không nằm trong tập ID dùng cho cạnh tranh. Ánh dùng `osm_ids` với `pipelines.load.grid_indicators.compute(..., excluded_ids=tuple(...))` để kiểm chứng C; không truyền khóa số nội bộ vào tham số này. Sau khi đổi thương hiệu, chạy lại `grid-indicators` để cập nhật metadata đối thủ đã lưu.

Kết quả thử trên DB riêng: 22/141 quán cà phê đã nạp trong phạm vi có tag nhận diện, tạo 7 nhóm ứng viên; 119 quán chưa có nhận diện bằng tag. Cả 596 POI giữ nguyên ID và bằng chứng xác minh. Độ phủ OSM vẫn partial; tỷ lệ có tag trên tập đã nạp không đại diện mức bao phủ mọi quán thực tế. Script kiểm chứng chuỗi của Ánh và xác nhận hoạt động độc lập chưa thực hiện.

### 1. Ranh giới xã/phường và điểm quan tâm (OpenStreetMap)

```bash
docker compose exec backend python -m pipelines.run admin         # kiểm tra và rollback
docker compose exec backend python -m pipelines.run admin --apply # nạp catalog sau khi đã kiểm tra log
docker compose exec backend python -m pipelines.run osm --scope-only
docker compose exec backend python -m pipelines.run osm --probe   # xem cấp OSM trong khung tải
docker compose exec backend python -m pipelines.run osm
```

- `osm` giữ ranh giới chuẩn hóa mã và ranh giới hành chính theo mã phường, tải POI/đường và lọc vùng đệm 800 m. Upsert giữ ID, brand và bằng chứng xác minh; không xóa đối tượng vắng trong lần tải hoặc dữ liệu ngoài phạm vi. Dữ liệu demo được giữ nguyên để tránh xóa ngầm; xem `has_demo` trước khi chụp kết quả.
- BBOX nhỏ hơn vùng đệm được ghi partial. Nạp từ `--input <Overpass JSON>` và `--roads-input <Overpass JSON>` cũng ghi partial vì raw cũ thiếu bằng chứng khung tải. GeoJSON không dùng cho hai tham số này.
- Overpass quá tải: chạy lại sau; không thu nhỏ BBOX rồi coi vùng đệm đã phủ đủ. Kết quả có `remark` bị từ chối. Báo cáo ở `data/processed/`, raw đợt tải ở `data/raw/osm/`.

### 2. Dân số ước tính (WorldPop, chỉ phường được chọn)

Tải [tệp GeoTIFF](https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/VNM/v1/100m/constrained/vnm_pop_2025_CN_100m_R2025A_v1.tif) (~72 MB) vào `data/raw/population/`, rồi chạy:

```bash
docker compose exec backend python -m pipelines.run worldpop --ward-code 00166 --period 2025
```

Chỉ upsert mã/kỳ WorldPop được chọn, không xóa kỳ khác hoặc dữ liệu tỉnh/VN. Số có dữ liệu mang nhãn **"Ước tính"** (`modeled`). Nếu có nodata trong phường, ghi population=null và coverage=partial; tổng ô có giá trị chỉ nằm trong log chẩn đoán. Không tự coi nodata là 0. Chi tiết chạy và bằng chứng: giới hạn phạm vi Cầu Giấy và nạp dữ liệu (tài liệu cục bộ).

### 3. Dân số công bố (nếu có nguồn thật; được ưu tiên hơn WorldPop)

Với dân số **cấp tỉnh**, sau khi đã nạp catalog chuẩn hóa mã và ranh giới hành chính:

```bash
docker compose exec backend python -m pipelines.run province-template
docker compose exec backend python -m pipelines.run province-population          # xem trước, rollback
docker compose exec backend python -m pipelines.run province-population --apply
```

Input mặc định là `data/raw/population/dan_so_34_tinh_2025.xlsx`. Cũng nhận đường dẫn CSV với cột `geo_code,period,population,unit,source_id,source_url,geography_version,source_note`; giữ mã có số 0 đầu, dấu chấm thập phân, không dấu nhóm nghìn. Template và báo cáo đối soát ở `data/processed/`. Chỉ đủ 34 tỉnh cùng kỳ/nguồn/địa giới mới ghi tổng VN; nguồn tổng dẫn xuất tách riêng và ghi chênh lệch với dòng cả nước công bố. Batch thiếu trả tổng NULL. Không phân bổ dân số tỉnh xuống phường/ô.

API vùng trả cùng một kỳ cho tỉnh/VN, bổ sung `parent_code`, `pop_level`, `pop_unit`, `pop_geography_version`, `pop_quality_flag`. Tỉnh thiếu trong batch mới không được lấp bằng năm hoặc batch cũ; hồ sơ ghi rõ nguồn và lý do thiếu. Số từ bản xuất được đánh observed nhưng trạng thái sơ bộ/chính thức của bộ hiện có chưa được xác nhận. Lệnh nhập tay cũ bên dưới vẫn dành cho dữ liệu theo hợp đồng cũ:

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

Test chạy không có token WeMap nên không kiểm tra phần bản đồ. Phần bản đồ phải thử tay với token thật.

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
| GET | `/api/v1/survey/summary?geo_code=` | Trạng thái chưa khảo sát tại phường/ô và báo cáo khách hàng tham khảo riêng |
| POST | `/api/v1/scoring/rank` | Điểm cơ hội theo trọng số, kèm giải thích và độ tin cậy |
| GET | `/health` | Kiểm tra backend và database |

Ví dụ:

```bash
curl "http://localhost:8000/api/v1/search/places?q=cau%20giay"
curl -X POST http://localhost:8000/api/v1/scoring/rank \
     -H "Content-Type: application/json" \
     -d '{"weights": {"size": 30, "access": 25, "demand": 25, "competition": 20}}'
```

### Tóm tắt khách hàng

`GET /api/v1/survey/summary?geo_code=00166` nhận mã phường hoặc `cell_id` tồn tại, yêu cầu schema 0002 trở lên. Với ô, truyền mã nguyên vẹn qua query parameter để client tự mã hóa URL. Tỉnh/cả nước hoặc mã không tồn tại trả 404; thiếu/rỗng mã hoặc dài hơn 250 ký tự trả 422.

Response có `geo_code`, `name`, `level` (`xa_phuong` hoặc `grid`), `parent_code`, `grid_version`. Phường không có phiên bản lưới; ô có `parent_code` là mã phường. `sample_size=0`, `insufficient_sample=true`, `survey_status=not_collected`, `d_raw=null` luôn mô tả khảo sát địa phương chưa thu thập.

Các nhóm khảo sát địa phương luôn có `reason` và giá trị null: `needs.purchase_reasons`; `preferences.preferred_drinks`, `maximum_acceptable_price_vnd`; `behavior.purchases_per_week`, `spending_per_visit_vnd`, `walking_distance_m`. Không lấy chi tiêu hoặc tỷ lệ của báo cáo bên ngoài để điền vào các trường này.

`reference_insights` trả các thống kê trong `market_insights`, dùng chung cho các phường/ô, không nội suy theo vị trí. Mỗi dòng giữ `source_id`, `source_name`, `source_version`, `indicator_id`, `indicator_name`, `segment`, `period`, `geography_scope`, `population_scope`, `study_sample_size`, `denominator`, `value` (JSON number hoặc null), `unit`, `method`, `source_page`, `source_url`, `limitations`, `missing_reason`; luôn có `observation_status=secondary_report` và `is_local_estimate=false`. Các kỳ/phiên bản/phân nhóm giữ riêng, không cộng cỡ mẫu hoặc tỷ lệ. `reference_note` giải thích phạm vi và trường hợp chưa có báo cáo. Schema đầy đủ xem `/docs` hoặc `/openapi.json`.

Ví dụ các phần response để Tùng dựng client/mock (đã rút gọn; response thật còn metadata địa bàn và các trường nguồn nêu trên):

```json
{
  "sample_size": 0,
  "insufficient_sample": true,
  "survey_status": "not_collected",
  "d_raw": null,
  "reference_insights": [
    {
      "indicator_id": "average_spending_per_guest",
      "value": 63000,
      "unit": "VND/khách/lượt",
      "study_sample_size": 200,
      "denominator": null,
      "geography_scope": "Hà Nội và TP.HCM",
      "is_local_estimate": false
    }
  ]
}
```

Nếu chưa nạp báo cáo: HTTP 200, `reference_insights=[]`, vẫn giữ số phiếu bằng 0 và các trường địa phương null; không coi danh sách rỗng là kết quả khảo sát không có nhu cầu. Mã sai: HTTP 404 với `{"detail":"Không tìm thấy phường hoặc ô lưới"}`. Các mẫu response đầy đủ đã lưu cục bộ tại `data/processed/api-examples/survey-summary-*.json` (không commit). Frontend cần hiển thị phần “Chưa khảo sát tại địa bàn” và “Tham khảo nghiên cứu bên ngoài” riêng; không đổi tên chi tiêu thành giá tối đa chấp nhận.

`POST /api/v1/survey/count` vẫn dùng để đếm điểm/dân số trong đa giác, không phải đếm phiếu khách hàng. Chưa tích hợp client/mock hoặc giao diện mới của Tùng trong thay đổi backend này.

## Triển khai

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
