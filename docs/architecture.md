# Kiến trúc VietMarket Map

Hệ thống gồm **hai ứng dụng Python riêng** và một cơ sở dữ liệu, chạy chung bằng Docker Compose:

- **backend/**: FastAPI chỉ trả JSON (`/api/v1`), giữ toàn bộ nghiệp vụ, SQL PostGIS, migration Alembic và pipeline nạp dữ liệu.
- **frontend/**: FastAPI + Jinja2 + HTMX, render giao diện và gọi backend qua HTTP. Frontend không kết nối database và không tính toán số liệu.
- **db**: PostgreSQL/PostGIS.

Mỗi ứng dụng có `pyproject.toml`, `uv.lock`, `Dockerfile` và thư mục `tests/` riêng.

## Sơ đồ thành phần

```text
 Trình duyệt (chỉ nói chuyện với frontend)
 ┌───────────────────────────────────────────────────────────────┐
 │  Trang Jinja2 (map.html): bộ lọc | bản đồ | hồ sơ, xếp hạng  │
 │   ├─ HTMX ──────────── GET/POST /ui/*  → mảnh HTML (partials) │
 │   └─ static/js/map.js ─ GET /api/v1/*  → GeoJSON (qua proxy)  │
 │        └─ WeMap GL JS (CDN): Map, Source+Layer, Popup,        │
 │           WeGeocoder, WeStyleSelector  ── API WeMap (token)   │
 └───────────────────────────────────────────────────────────────┘
                 │                           │
                 ▼                           ▼
 ┌──────────────────── frontend (FastAPI, cổng 8080) ────────────┐
 │  routes.py: "/", /ui/*  → render templates/partials           │
 │             /api/v1/*   → chuyển tiếp nguyên văn (proxy GET)  │
 │  api_client.py (httpx) ───────────────┐                       │
 └───────────────────────────────────────┼───────────────────────┘
                                         ▼  HTTP JSON
 ┌──────────────────── backend (FastAPI, cổng 8000) ─────────────┐
 │  api/v1/endpoints (/api/v1)  →  services/  →  repositories/   │
 │                                 điểm, hồ sơ,    SQL PostGIS   │
 │                                 đếm vùng                      │
 └───────────────────────────┬───────────────────────────────────┘
                             ▼
                 ┌───────── db (PostGIS) ─────────┐
                 │ sources, admin_units, pois,    │◄── backend/alembic/versions (schema)
                 │ indicator_values, area_stats,  │
                 │ area_overview                  │◄── backend/pipelines (nạp dữ liệu)
                 └────────────────────────────────┘
                                                     ▲
                       OpenStreetMap (Overpass), WorldPop, CSV công bố
```

## Luồng dữ liệu

1. **Nạp dữ liệu** (`docker compose exec backend python -m pipelines.run <nguồn>`): `extract/` tải dữ liệu thô (Overpass, GeoTIFF WorldPop, CSV), `transform/` chuyển thành đa giác và điểm đã phân loại, `load/` ghi vào PostGIS và làm mới `area_stats`. Mỗi bản ghi gắn `source_id` và `observation_status` (quan sát, ước tính, khảo sát, demo). Tệp thô nằm ở `data/` gốc repo, gắn vào container backend tại `/data`.
2. **Mở trang**: frontend gọi `GET /api/v1/meta` của backend (số liệu tổng quát, trọng số mặc định, nhãn) rồi render `map.html`. Backend không trả lời thì trang vẫn hiện, kèm thông báo lỗi.
3. **Bản đồ**: `map.js` tải `/api/v1/regions` và `/api/v1/pois` từ chính frontend; frontend chuyển tiếp sang backend (không cần CORS, trình duyệt không cần biết địa chỉ backend). Tô màu bằng biểu thức `step` theo phân vị; source và layer được thêm lại sau mỗi lần đổi style.
4. **Chọn địa bàn**: click bản đồ, kết quả tìm kiếm hoặc tên trong bảng xếp hạng đều gọi `selectArea()` trong `map.js`; HTMX nạp `/ui/regions/{geo_code}/profile`, frontend lấy `GET /api/v1/regions/{geo_code}/profile` rồi render mảnh HTML.
5. **Xếp hạng**: form trọng số gửi `POST /ui/ranking`; frontend gọi `POST /api/v1/scoring/rank`, backend tính điểm bằng `services/scoring.py`. Frontend chỉ lọc danh sách khu vực đã ghim để so sánh (tối đa `max_compare` do backend trả).
6. **Vùng khảo sát**: `map.js` gửi đa giác tới `POST /ui/survey-count`; frontend chuyển tới `POST /api/v1/survey/count`, PostGIS đếm điểm và ước tính dân số theo tỷ lệ diện tích giao.

## Nguyên tắc

- **Một nguồn sự thật cho nghiệp vụ**: chỉ backend tính số. Trang HTMX lấy số liệu từ cùng JSON API mà bên ngoài dùng, nên hai bên luôn khớp.
- **Gọi một chiều**: frontend → backend. Backend không biết gì về giao diện (không có template, không có tệp tĩnh).
- **JavaScript chỉ hiển thị**: điều khiển bản đồ và trang Phân tích, lọc và sắp xếp; điểm số do backend tính.
- **Token WeMap** chỉ frontend cần: đọc từ biến môi trường, chèn vào `window.APP_CONFIG` khi render trang. Token chạy trong trình duyệt nên phải giới hạn theo tên miền ở phía WeMap.
- **Schema chỉ đổi qua migration** trong `backend/alembic/versions/`. Migration viết tay bằng SQL vì có view, materialized view và chỉ mục không gian.
- **Test tách theo ứng dụng**: backend test với database `vmm_test`; frontend unit test dùng backend giả (`httpx.MockTransport`), integration và e2e chạy với backend thật đã nạp dữ liệu mẫu (`python -m tests.seed`).
- **Không cache** ở bản đồ án: một địa bàn thí điểm với chỉ mục GIST là đủ nhanh. Thêm cache khi đo thấy chậm.

## Đã thêm theo từng tuần

| Tuần | Thêm vào |
| --- | --- |
| 3 | Ranh giới và dân số 34 tỉnh; nhu cầu khách hàng từ nguồn thứ cấp (không có bảng khảo sát) |
| 4 | Lưới 250 m Cầu Giấy lưu trong tệp dữ liệu, điểm theo ô (60% hút khách, 40% ít cạnh tranh), nhãn tin cậy; vùng phục vụ 5/10/15 phút; Marker, gom cụm, chỉ đường ô tô bằng WeMap |
| 5 | `users`, `user_sessions`, `subscriptions`, `payments`, `projects`; phiên đăng nhập lưu trong database, frontend giữ mã phiên trong cookie HttpOnly; xuất PDF bằng ReportLab; triển khai Vercel và Neon |
