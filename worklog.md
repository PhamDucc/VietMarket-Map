# Worklog code: 3 ngày nước rút (14–16/12/2026), 3 người

Phân chia **phần code** còn lại của [PLAN.md](PLAN.md) cho 3 thành viên: **Tùng** (giao diện), **Ánh** (mô hình điểm và API nghiệp vụ), **Tú** (dữ liệu và triển khai). Số giờ ghi ở từng việc là ước lượng dùng để cân tải.

- **Việc không chồng chéo:**
  - mỗi file chỉ một người sửa (xem [Phân vùng file](#phân-vùng-file));
  - mỗi việc chỉ một người làm;
  - mỗi hợp đồng API chỉ một người chốt.
- Mỗi người khoảng 36 giờ, tức gần 12 giờ mỗi ngày. Vì vậy chỉ giao cố định các việc **P0**. Việc P1 cũng đã có người nhận sẵn, chỉ làm khi xong P0.
- Gói Pro và VNPay đã bỏ (13/12/2026): mọi tài khoản dùng được hết tính năng.
- **Phạm vi cập nhật 15/12/2026:** nhóm chỉ dùng dữ liệu có sẵn; không phát phiếu, phỏng vấn hoặc đi thực địa. Thông tin khách hàng lấy từ báo cáo công khai và ghi đúng phạm vi nghiên cứu. D theo ô không có dữ liệu, giữ null; số phiếu của nhóm bằng 0. Không coi số người trong báo cáo bên ngoài là mẫu khảo sát của Cầu Giấy.
- Các việc ngoài code (báo cáo, ảnh chụp, slide, video) nhóm tự chia, không ghi ở đây. Yêu cầu khảo sát của báo cáo gốc được ghi là chưa thực hiện; phạm vi mới không tự chứng minh đã đạt yêu cầu đó.

## Quy tắc

- **Ưu tiên:**
  - P0 phải có để nghiệm thu.
  - Sau buổi họp sáng ngày 2, nếu P0 chậm thì áp dụng mục [Cắt giảm](#cắt-giảm-nếu-trễ).
- **Mỗi việc một nhánh `feature/<việc>`, một PR nhỏ.** PR cần CI xanh và một người duyệt:
  - Ánh duyệt PR của Tú và của Tùng;
  - Tú duyệt PR của Ánh.
- **Chỉ sửa file trong vùng của mình.** Cần thay đổi ở vùng người khác thì nhắn người đó làm, không tự sửa. Ví dụ: Tú cần thêm thư viện thì nhờ Ánh sửa `backend/pyproject.toml`.
- **Giữ kiến trúc:**
  - SQL và nghiệp vụ nằm trong `backend/`;
  - `frontend/` chỉ hiển thị, gọi backend qua `api_client.py`;
  - JavaScript chỉ có trong `frontend/app/static/js/map.js`;
  - schema chỉ đổi bằng migration mới.
- **Endpoint mới:**
  - người làm backend viết schema, test và chốt hợp đồng trong bảng dưới;
  - Tùng viết hàm trong `frontend/app/api_client.py` và route giả trong `frontend/tests/unit/test_routes.py` theo hợp đồng đó, nên không phải chờ API thật.
- **Test:** ai viết code nào thì viết test cho code đó, trong **file test mới** của riêng mình (ví dụ Ánh: `tests/unit/test_confidence.py`, `tests/integration/test_grid.py`). Không thêm test vào file của người khác. Cần thêm fixture dùng chung thì nhờ Tú.

## Phân vùng file

| Người | Được sửa | Không sửa |
| --- | --- | --- |
| **Tùng** | Toàn bộ `frontend/`: `app/` (routes, `api_client.py`, `ui.py`), `templates/`, `static/js/map.js`, `static/css/`, `tests/` (unit, integration, e2e), `pyproject.toml`, `uv.lock`, `Dockerfile` của frontend | Mọi thứ trong `backend/` |
| **Ánh** | `backend/app/core/` (`config.py`, `security.py`); `backend/app/api/` (`deps.py`, `v1/router.py`); endpoint, service, repository, schema của: `meta`, `scoring`/`ranking`, `grid`, `search`, `locations`, `distance`, `auth`, `projects`, `reports`; `backend/app/reports/`; migration `0003`; `backend/pyproject.toml`, `uv.lock`, `Dockerfile`; test cho các phần trên; `docs/test-cases.md`; cập nhật `PLAN.md` và `docs/reports/mapping-bao-cao.md` | `backend/pipelines/`, migration `0002`, `frontend/` |
| **Tú** | `backend/pipelines/`; migration `0002`; endpoint, service, repository, schema của: `regions`, `pois`, `survey`, `stats`; `backend/tests/fixtures/`, `backend/tests/seed.py`, `backend/tests/conftest.py`, `backend/tests/integration/test_api.py` (file cũ); test cho các phần trên; `backend/scripts/`; `docker-compose.yml`, file cấu hình triển khai; `.github/workflows/` | `backend/app/core/`, `backend/app/api/`, `backend/pyproject.toml`, `Dockerfile`, `frontend/` |

Endpoint mới của Tú đặt trong file endpoint sẵn có của Tú (`regions.py`, `survey.py`), nên không phải sửa `router.py` của Ánh.

## Tổng quan

| Người | Mảng chính | Ngày 1 (14/12) | Ngày 2 (15/12) | Ngày 3 (16/12) | Tổng |
| --- | --- | --- | --- | --- | --- |
| **Tùng** | Giao diện | Thử token thật; chú giải; lớp lưới; trang đăng nhập; gom cụm điểm | Drill-down cả nước → tỉnh → phường; giao diện tìm kiếm; Marker 400/800 m; công cụ đo khoảng cách | So sánh ô; WeRouting; trang dự án + nút PDF; mục "Khách hàng"; Playwright | ~36h |
| **Ánh** | Mô hình điểm, API nghiệp vụ | Điểm theo ô; độ tin cậy; tài khoản; API khoảng cách | API lưới; tìm kiếm theo tiêu chí và vùng phục vụ; `locations/analyze` | Dự án; xuất PDF; độ nhạy; kiểm chứng chuỗi; bộ 10 ca kiểm thử | ~36h |
| **Tú** | Dữ liệu, PostGIS, triển khai | Migration 0002; BBOX Cầu Giấy; 34 tỉnh + mã hành chính; lưới 250 m; trục đường | Dân số tỉnh + cả nước; API vùng theo cấp; chỉ số Q/A/C; báo cáo thị trường; D thiếu dữ liệu | API tóm tắt khách hàng; chuẩn hóa thương hiệu OSM; đo tốc độ; triển khai; CI | ~36h |

## Hợp đồng chốt sáng ngày 1

Mỗi hợp đồng có **một người chốt**: người làm phần backend. Tùng đọc hợp đồng để làm giao diện trên backend giả.

| Hợp đồng | Người chốt | Nội dung |
| --- | --- | --- |
| Schema 0002 | Tú | `grid_cell(cell_id, geo_code, geom)`; `market_insights` lưu thống kê thứ cấp và metadata nguồn/phạm vi/kỳ/cỡ mẫu nghiên cứu; `pois` thêm `brand`, `verify_status`, `price_range`, `open_hours`; `indicator_values` dùng `quality_flag`, `geography_version` đã có trong 0001; `sources` thêm `accessed_at`. Bảng `users`, `projects` để ở migration `0003` của Ánh (`down_revision = "0002"`) |
| Chỉ số thô theo ô | Tú | Q, A, C, D ghi vào `indicator_values` với `geo_code = cell_id`. `indicator_id` là `q_raw`, `a_raw`, `c_raw`, `d_raw`. D giữ null vì không khảo sát; Ánh chỉ đọc, không ghi |
| API vùng theo cấp | Tú | `GET /api/v1/regions?level=quoc_gia\|tinh\|xa_phuong&parent=` trả GeoJSON; `GET /api/v1/regions/{geo_code}/profile` cho cả tỉnh và cả nước, mỗi chỉ tiêu có `level` để giao diện ghi "cấp tỉnh" |
| API khách hàng | Tú | `GET /api/v1/survey/summary?geo_code=` trả `sample_size=0`, `insufficient_sample=true`, thống kê khảo sát địa phương null và `reference_insights` riêng có nguồn/kỳ/phạm vi/`study_sample_size` |
| API lưới | Ánh | `GET /api/v1/grid?weights=` trả GeoJSON các ô, kèm `score`, `confidence_label`, `needs_survey`; `GET /api/v1/grid/{cell_id}/profile` có phần đóng góp Q/A/D/C, độ tin cậy, ghi chú độ nhạy |
| API tìm kiếm | Ánh | `GET /api/v1/search/cells?min_score=&max_competitors=&school_within=`; `POST /api/v1/search/area {point, radius_m} hoặc {polygon}`; kết quả có năm, cấp dữ liệu, nguồn, thông báo khi rỗng |
| API vị trí | Ánh | `POST /api/v1/locations/analyze {lng, lat}` trả về: số quán trong 400 m và 800 m; quán gần nhất và khoảng cách; số trường, văn phòng, điểm xe buýt trong 400 m; dân số ước tính trong 400 m; S và độ tin cậy của ô chứa điểm; **3 điểm hút khách gần nhất kèm tọa độ** (cho WeRouting) |
| API khoảng cách | Ánh | `GET /api/v1/distance?from=lng,lat&to=lng,lat` trả mét |
| Tài khoản, dự án, PDF | Ánh | Backend cấp JWT; frontend giữ JWT trong cookie `HttpOnly` và gửi header `Authorization`. CRUD `/api/v1/projects`; `POST /api/v1/projects/{id}/report.pdf` nhận ảnh canvas. Chỉ lưu dự án và xuất PDF cần đăng nhập |

---

## Trần Quang Tùng: giao diện (~36h)

Mọi việc dưới đây chỉ sửa trong `frontend/`. Mỗi việc gồm: hàm `api_client`, route giả trong test, route `/ui/*`, template hoặc partial, phần `map.js` liên quan và test.

### Tùng · Ngày 1 (~12,5h)

- [ ] **P0 (~1,5h). Thử bản đồ với token thật:** rê chuột, click, vẽ vùng, đổi style; tab Console không có lỗi.
- [ ] **P0 (~2h). Chú giải và cách tô màu:**
  - chú giải ghi đơn vị, năm, nguồn;
  - bán kính điểm theo zoom bằng `interpolate`, màu theo `match`;
  - nhãn "cấp tỉnh" cho chỉ tiêu có `level = tinh`.
- [ ] **P0 (~4h). Lớp lưới theo S** (PLAN 4.4), trên backend giả theo hợp đồng API lưới:
  - chú giải thang 0–100 và công thức đang dùng;
  - ô tin cậy thấp vẽ viền nét đứt, kèm nhãn "Cần khảo sát thêm";
  - partial hồ sơ ô (S, đóng góp Q/A/D/C, độ tin cậy, ghi chú độ nhạy);
  - kéo trọng số thì tô lại lưới.
- [ ] **P0 (~2h). Trang đăng ký, đăng nhập** (`templates/auth/`):
  - form có chống CSRF;
  - giữ JWT trong cookie `HttpOnly`;
  - thanh trên cùng hiện tên người dùng và nút đăng xuất.
- [ ] **P0 (~3h). Gom cụm điểm** (PLAN 4.7; ca kiểm thử "cụm điểm tách đúng khi phóng to"):
  - source khai báo `cluster: true, clusterMaxZoom: 14, clusterRadius: 40`;
  - layer cụm (`step` theo `point_count`), layer số lượng, layer điểm lẻ theo `category`;
  - click cụm thì gọi `getClusterExpansionZoom` rồi phóng tới;
  - thêm lại layer sau khi đổi style.

### Tùng · Ngày 2 (~12,5h)

- [ ] **P0 (~4h). Lớp 34 tỉnh và drill-down** (PLAN 3.5), dùng API vùng theo cấp của Tú (11:00):
  - ba cấp: **cả nước → tỉnh → phường**;
  - mở trang ở mức cả nước, hồ sơ cả nước hiện tổng dân số và số tỉnh;
  - tô tỉnh theo dân số;
  - click tỉnh thì `flyTo` và nạp hồ sơ;
  - nút "lên một cấp".
- [ ] **P0 (~3h). Giao diện tìm kiếm** theo tiêu chí và theo vùng phục vụ (điểm + bán kính hoặc vẽ đa giác):
  - click kết quả thì bay tới ô;
  - không có kết quả thì hiện thông báo của backend.
- [ ] **P0 (~4h). Marker kéo thả** (PLAN 4.5):
  - `dragend` gọi `/ui/locations/analyze`;
  - vẽ hai vòng 400 m và 800 m;
  - Popup dùng `setDOMContent`;
  - nút mở hồ sơ ở cột phải;
  - khởi tạo map với `preserveDrawingBuffer: true` (cần cho PDF).
- [ ] **P0 (~1,5h). Công cụ đo khoảng cách đường thẳng** (tuần 1 mục 2.2, thao tác bắt buộc): click 2 điểm trên bản đồ, gọi API khoảng cách, hiện số mét theo định dạng Việt Nam.

### Tùng · Ngày 3 (~11h)

- [ ] **P0 (~2,5h). So sánh tối đa 5 ô**, cập nhật ngay khi kéo trọng số.
- [ ] **P0 (~3,5h). WeRouting** (PLAN 3.7, 4.6):
  - thử profile `foot`/`car` xem API có trả vùng theo thời gian không; nếu không thì giao diện ghi rõ "bán kính, không phải thời gian di chuyển";
  - thêm control profile `foot`;
  - hồ sơ vị trí hiện 3 điểm hút khách do `locations/analyze` trả về, bấm vào thì vẽ tuyến đi bộ tới Marker.
- [ ] **P0 (~2h). Trang dự án** (`/projects`):
  - danh sách dự án, nút lưu dự án đang mở;
  - mở dự án khôi phục đúng Marker, trọng số và danh sách so sánh;
  - nút "Xuất PDF" gửi kèm ảnh canvas.
- [ ] **P0 (~1h). Mục "Khách hàng"** trong hồ sơ địa bàn và hồ sơ ô:
  - hiện thông tin tham khảo thị trường từ API của Tú kèm nguồn, kỳ, phạm vi và cỡ mẫu nghiên cứu;
  - ghi rõ chưa có khảo sát tại địa bàn; không gán cỡ mẫu báo cáo bên ngoài cho phường/ô.
- [ ] **P0 (~2h). Playwright** cho drill-down, so sánh, Marker, nhãn ước tính/thiếu dữ liệu, đổi style không mất lớp; cập nhật e2e cũ cho giao diện mới. Phần cần token (cụm điểm, WeRouting) thử tay với token thật, ghi kết quả gửi Ánh.

## Chu Đức Ánh: mô hình điểm và API nghiệp vụ (~36h)

### Ánh · Ngày 1 (~12h)

- [ ] **P0 (~4h). Điểm theo ô** (`backend/app/services/scoring.py`, PLAN 4.2):
  - đọc `q_raw`, `a_raw`, `c_raw`, `d_raw` của Tú;
  - chuẩn hóa bằng percentile rank 0–100;
  - công thức gốc `S = 0,30Q + 0,25A + 0,25D − 0,20C`, trọng số theo người dùng; D luôn null trong phạm vi hiện tại. Ánh chốt và kiểm thử chính sách thiếu D, trả `missing_indicators` và phiên bản phương pháp; trước khi có chính sách, điểm dùng D trả null. Không thay D bằng 0 hay âm thầm phân phối lại trọng số;
  - trả phần đóng góp của từng chỉ số.
  - Có unit test, không cần DB, nên làm được trước khi có lưới.
- [ ] **P0 (~3h). Độ tin cậy** (`backend/app/services/confidence.py`):
  - 4 tiêu chí: số phiếu, % quán đã xác minh, độ mới dữ liệu, số chỉ số ước tính;
  - xếp loại Cao / TB / Thấp;
  - ô không có phiếu thì hạ độ tin cậy, không coi D = 0;
  - nhãn "Cần khảo sát thêm" cho ô thuộc top 20% theo S nhưng tin cậy thấp.
  - Có unit test.
- [ ] **P0 (~4,5h). Tài khoản** (PLAN 5.2). Không chia gói: mọi tài khoản dùng được hết tính năng.
  - Migration `0003`: `users`, `projects`.
  - `core/security.py`: bcrypt hoặc argon2, JWT.
  - `POST /auth/register`, `POST /auth/login`, `GET /auth/me`.
  - `require_user` trong `api/deps.py`, chỉ dùng cho lưu dự án và xuất PDF.
  - Có test: chưa đăng nhập nhận 401, đã đăng nhập nhận 200.
- [ ] **P0 (~0,5h). API khoảng cách** `GET /api/v1/distance`: `ST_Distance` trên `geography`, trả mét; có integration test.

### Ánh · Ngày 2 (~11,5h)

- [ ] **P0 (~4h). API lưới** (sau khi có Q/A/C của Tú lúc 14:00; trước đó test bằng dữ liệu giả):
  - `GET /api/v1/grid`, `GET /api/v1/grid/{cell_id}/profile`;
  - mở rộng `POST /api/v1/scoring/rank` cho cấp ô;
  - có integration test.
- [ ] **P0 (~2h). Tìm kiếm theo tiêu chí** `GET /api/v1/search/cells` (PLAN 4.3):
  - kết quả ghi năm, cấp dữ liệu, nguồn;
  - không có kết quả thì báo rõ.
- [ ] **P0 (~2h). Tìm kiếm theo vùng phục vụ** `POST /api/v1/search/area`: nhận điểm + bán kính hoặc đa giác, dùng `ST_DWithin`/`ST_Within`.
- [ ] **P0 (~3,5h). `POST /api/v1/locations/analyze`** (PLAN 4.5): endpoint, service, repository, schema và integration test.
  - Vòng 400/800 m tạo bằng `ST_Buffer` trên `geography`.
  - Trả thêm 3 điểm hút khách gần nhất kèm tọa độ.
  - **Xong trước 21:00.**

### Ánh · Ngày 3 (~12,5h)

- [ ] **P0 (~3h). Dự án** (PLAN 5.3): CRUD `/api/v1/projects`; chỉ chủ dự án truy cập được, người khác nhận 404. **Xong trước 11:00.**
- [ ] **P0 (~4,5h). Xuất PDF** (PLAN 5.4):
  - dùng WeasyPrint với mẫu `backend/app/reports/report.html`;
  - thêm thư viện hệ thống vào `backend/Dockerfile`;
  - nội dung gồm: ảnh bản đồ, địa chỉ, số liệu vị trí, S và phần đóng góp, độ tin cậy, nhãn "ước tính", nguồn, ngày xuất, © WeMap, © OpenStreetMap, câu "không phải khuyến nghị đầu tư";
  - chưa có reverse geocoding thì mục địa chỉ ghi tọa độ và tên phường.
- [ ] **P0 (~1,5h). Phân tích độ nhạy** (tuần 4 mục 2):
  - lần lượt tăng và giảm từng trọng số 10 điểm %, đếm số ô trong top 10 vẫn giữ hạng;
  - ô chỉ lọt top dưới một bộ trọng số thì thêm ghi chú vào `grid/{cell_id}/profile`;
  - dùng lại `rank_with_sensitivity` đã có; có unit test.
- [ ] **P0 (~2h). Script kiểm chứng chuỗi** (PLAN 4.8), chạy sau khi Tú nạp `brand` lúc 12:00:
  - loại cửa hàng chuỗi khỏi lớp đối thủ, tính lại S;
  - đo % cửa hàng chuỗi nằm trong top 20% ô.
- [ ] **P0 (~1h). Bộ 10 ca kiểm thử** (PLAN 4.10): `docs/test-cases.md` liệt kê 10 ca theo [bảng đối chiếu](#đối-chiếu-ca-kiểm-thử-và-tiêu-chí-nghiệm-thu), mỗi ca trỏ tới test của người phụ trách, hoặc ghi "thử tay" kèm kết quả Tùng gửi.
- [ ] **P0 (~0,5h).** Cuối ngày 3, cập nhật `PLAN.md` và `docs/reports/mapping-bao-cao.md` theo các PR đã merge của cả nhóm.

## Lê Đình Tú: dữ liệu và triển khai (~36h)

### Tú · Ngày 1 (~12,5h)

- [ ] **P0 (~3h). Migration `0002`** theo hợp đồng; có `downgrade` và chỉ mục GIST. **Merge trước 12:00.** **Cập nhật 15/12:** đã có code và test tại `backend/alembic/versions/0002_spatial_market.py`, `backend/tests/integration/test_migrations.py`; 39 test backend qua trên DB riêng `vmm_t01_test`, ruff/format/mypy qua. Hợp đồng: `docs/data-contract-0002.md`. Chưa review/merge, chưa tích hợp 0003, chưa áp lên DB thật; checkbox merge giữ mở.
- [ ] **P0 (~1,5h). Phạm vi Cầu Giấy:**
  - đổi `BBOX` mặc định trong `docker-compose.yml`;
  - chạy lại `pipelines.run osm` và `worldpop`.
- [ ] **P0 (~4h). Ranh giới 34 tỉnh và mã hành chính** (`backend/pipelines/extract/admin_boundaries.py`, cấp `tinh`):
  - `geo_code` của tỉnh và phường Cầu Giấy dùng **mã hành chính chính thức** thay cho mã OSM (`OSM-R…`), để kiểm thử "đối chiếu mã hành chính" được;
  - điền `parent_code` và `valid_from` cho phường;
  - chưa có nguồn rõ giấy phép thì nạp bản tạm, gắn nhãn "dữ liệu minh họa";
  - cập nhật `backend/tests/fixtures/` nếu đổi dạng mã.
- [ ] **P0 (~3h). Lưới 250 m** (`backend/pipelines/transform/grid.py`, lệnh `pipelines.run grid`):
  - tạo ô trong UTM 48N, đổi về EPSG:4326, ghi vào `grid_cell`;
  - có unit test kiểm tra kích thước ô.
- [ ] **P0 (~1h). Trục đường chính:** bổ sung vào pipeline OSM (cần cho chỉ số A). Chỉ nạp dữ liệu.

### Tú · Ngày 2 (~12,5h)

- [ ] **P0 (~2h). Dân số 34 tỉnh và đơn vị cả nước** (`pipelines.run population-province`):
  - đọc CSV dân số cấp tỉnh của Cục Thống kê vào `indicator_values` (`observation_status = 'observed'`, có năm và nguồn);
  - thêm đơn vị `VN` cấp `quoc_gia` làm `parent_code` của 34 tỉnh; dân số cả nước là tổng 34 tỉnh, ghi rõ cách tính;
  - có unit test cho phần đọc CSV.
- [ ] **P0 (~1,5h). API vùng theo cấp** (`regions.py`):
  - thêm tham số `level`, `parent` cho `GET /api/v1/regions`;
  - hồ sơ cho tỉnh và cả nước;
  - mỗi chỉ tiêu có `level`;
  - có integration test.
  - **Xong trước 11:00** để Tùng làm drill-down.
- [ ] **P0 (~5h). Chỉ số Q, A, C theo ô** (PLAN 4.1), dùng `::geography`. **Xong trước 14:00.**
  - Q: dân số WorldPop trong ô, cộng số trường và văn phòng trong 400 m.
  - A: khoảng cách tới điểm xe buýt và trục đường chính gần nhất.
  - C: số quán trong 400 m, có trọng số theo khoảng cách.
  - Có integration test cho cả ba.
- [ ] **P0 (~4h). Chuẩn hóa thông tin khách hàng từ báo cáo công khai** (thay pipeline khảo sát; chưa phải hoàn thành PLAN 4.9). **Xong trước 21:00.**
  - Đọc các chỉ tiêu đã trích có kiểm tra từ `data/raw/market_reports/`; ghi nguồn, trang, kỳ, địa bàn, đối tượng, cỡ mẫu và phương pháp của từng nghiên cứu.
  - Lưu thống kê tổng hợp riêng trong `market_insights`, không tạo phiếu `survey_response` từ báo cáo.
  - `d_raw` giữ null, số phiếu của nhóm bằng 0; không gán tỷ lệ nghiên cứu cho từng ô. Có test nhập lặp, metadata và dữ liệu thiếu.

### Tú · Ngày 3 (~11h)

- [ ] **P0 (~1,5h). API tóm tắt nhu cầu – mong muốn – hành vi** `GET /api/v1/survey/summary` (tuần 1 mục 3.4), lớp "Khách hàng" của đề bài. **Xong trước 11:00.**
  - Nhận mã phường hoặc ô, trả trạng thái chưa có khảo sát tại địa bàn: `sample_size=0`, `insufficient_sample=true`, các thống kê khảo sát địa phương là null.
  - Trả riêng `reference_insights` từ báo cáo bên ngoài, có địa bàn/kỳ/cỡ mẫu/phương pháp và nguồn; ghi rõ không đại diện riêng cho Cầu Giấy.
  - Giá chi tiêu không được đổi tên thành giá tối đa chấp nhận; nội dung nguồn không đo thì để thiếu. Tùng hiển thị phần tham khảo tách rõ khỏi thống kê địa phương.
  - Có integration test.
- [ ] **P0 (~3h). Chuẩn hóa thương hiệu từ dữ liệu có sẵn** (thay pipeline thực địa). **Xong trước 12:00.**
  - Ưu tiên tag `brand` và mã thương hiệu trong OSM; trường hợp chỉ có tên cần mapping có nguồn và đối soát, không ghép chuỗi mơ hồ.
  - Giữ quán chưa được kiểm tra là `unverified`; có trên OSM không chứng minh đang mở. Không yêu cầu đi thực địa hoặc thêm quán từ quan sát của nhóm.
  - Bàn giao ID chuỗi, nguồn nhận diện và độ phủ cho Ánh; có test chạy lại không làm mất metadata. Kiểm chứng chuỗi chỉ là kiểm tra nội bộ trên dữ liệu thứ cấp, không phải xác nhận thực địa độc lập.
- [ ] **P0 (~1h). Script đo thời gian phản hồi** (`backend/scripts/benchmark.py`; ca kiểm thử "Tốc độ"): đo ms của API hồ sơ, tìm kiếm, phân tích vị trí trên server đã triển khai; in trung vị và p95.
- [ ] **P0 (~5h). Triển khai** (PLAN 5.6):
  - dựng trước bằng code buổi sáng, triển khai lại sau khi đóng băng code;
  - nền tảng có HTTPS;
  - dùng hai `Dockerfile` sẵn có, không `--reload`, không bind mount. Cần sửa `backend/Dockerfile` thì nhờ Ánh, `frontend/Dockerfile` thì nhờ Tùng;
  - `JWT_SECRET`, `DATABASE_URL` đặt trên nền tảng, không để trong repo;
  - nạp dữ liệu thật lên server;
  - token WeMap giới hạn theo tên miền demo.
- [ ] **P0 (~0,5h).** CI xanh trên GitHub; bật bảo vệ nhánh `main`.

---

## Việc P1 làm nếu còn giờ

Mỗi việc P1 đã có người nhận theo vùng file. Chỉ làm khi đã xong hết P0 của mình:

| Thứ tự | Việc | Tú (backend) | Ánh (backend) | Tùng (giao diện) |
| --- | --- | --- | --- | --- |
| 1 | Lớp "Tuyến giao thông" (tuần 1 mục 4.1) | `GET /api/v1/roads` trả GeoJSON trục đường (~0,5h) | — | Lớp `line` có ô bật/tắt ở cột trái (~0,5h) |
| 2 | Reverse geocoding (tuần 4 mục 5, bước 7 kịch bản demo) | — | — | Route proxy gọi API geocoding của WeMap; Popup của Marker hiện địa chỉ và gửi kèm khi xuất PDF (~2,5h) |
| 3 | Năm, đơn vị, nguồn từng chỉ tiêu (tuần 1 mục 4.1) | Thêm năm, đơn vị, nguồn, cờ "trộn khác năm/cấp" vào `regions/{geo_code}/profile` (~1,5h) | — | Hiện các trường đó trong hồ sơ (~0,5h) |
| 4 | Bộ lọc năm và nguồn (tuần 1 mục 4.1, 4.2) | Tham số `year`, `source` cho `regions` (~1h) | — | Bộ lọc ở cột trái, cảnh báo khi trộn (~1,5h) |
| 5 | Luồng 4 bước (tuần 1 mục 4.3) | — | `GET /api/v1/grid/{cell_id}/hypotheses`: danh sách giả thuyết cần kiểm tra, sinh từ độ tin cậy và dữ liệu thiếu (~1h) | Thanh bước Chọn → Khám phá → So sánh → Xác minh; bước "Chọn" hiện ngành hàng, nhóm khách cố định và ô ngân sách (~2h) |

Việc P1 không làm thì ghi vào phần Hạn chế của báo cáo. Riêng reverse geocoding: nếu không làm thì sửa bước 7 kịch bản demo.

## Đối chiếu ba yêu cầu của đề bài

Đề bài: *xây dựng hệ thống hiểu thị trường và nhu cầu, mong muốn của khách hàng Việt Nam; (1) dựa trên bản đồ số; (2) lớp dữ liệu: cả nước, tỉnh, phường/xã, dân số, …; (3) chức năng: trực quan hóa, tìm kiếm, hỗ trợ ra quyết định.*

| Yêu cầu | Đã có trong code | Việc trong worklog này |
| --- | --- | --- |
| 1. Bản đồ số | WeMap GL JS, tô màu địa bàn, lớp điểm, popup, WeGeocoder, WeStyleSelector | Tùng: thử token thật, chú giải, drill-down, gom cụm, Marker, WeRouting, đo khoảng cách |
| 2. Lớp dữ liệu: cả nước, tỉnh | Bảng `admin_units` có `level`, `parent_code` | Tú: ranh giới 34 tỉnh, mã hành chính, dân số tỉnh, đơn vị cả nước, API vùng theo cấp |
| 2. Lớp dữ liệu: phường/xã, dân số | Ranh giới phường từ OSM, dân số WorldPop (ước tính) | Tú: phạm vi Cầu Giấy, lưới 250 m |
| 2. Lớp dữ liệu: "…" | Quán, trường, văn phòng, điểm xe buýt (OSM) | Tú: trục đường, thương hiệu từ OSM và báo cáo thị trường |
| Nhu cầu, mong muốn khách hàng | Chưa có (nhu cầu mới suy từ dân số) | Tú: thống kê thứ cấp, D null, API tham khảo. Tùng: mục "Khách hàng" ghi rõ chưa khảo sát địa phương |
| 3. Trực quan hóa | Tô màu theo chỉ số, độ trong suốt, bật/tắt lớp điểm, hồ sơ địa bàn | Tùng: lớp lưới theo S, so sánh ô |
| 3. Tìm kiếm | Theo tên và mã địa bàn, không dấu; địa chỉ qua WeGeocoder | Ánh: API theo tiêu chí, theo vùng phục vụ. Tùng: giao diện |
| 3. Hỗ trợ ra quyết định | Xếp hạng theo trọng số, so sánh, đếm quán/tiện ích/dân số trong vùng vẽ | Ánh: điểm theo ô, độ tin cậy, độ nhạy, phân tích vị trí, dự án, PDF, kiểm chứng chuỗi. Tùng: trang dự án |

Các lớp ưu tiên 2–3 trong báo cáo (sức mua, dòng người, giá mặt bằng, quy hoạch, ngập, đèn đêm, …) không làm trong 3 ngày; đã ghi ở mục "Ngoài phạm vi" của [PLAN.md](PLAN.md).

## Đối chiếu ca kiểm thử và tiêu chí nghiệm thu

Mọi ca kiểm thử (tuần 4 mục 10) và tiêu chí nghiệm thu (tuần 5 mục 4) đều có việc code tương ứng:

| Ca kiểm thử / tiêu chí | Việc code | Kiểm tra bằng |
| --- | --- | --- |
| Đi từ bản đồ Việt Nam tới phường, mở đúng hồ sơ theo mã hành chính | Tú: mã chính thức, API vùng theo cấp. Tùng: drill-down | Playwright + thử tay |
| Bản đồ và số liệu đồng bộ khi chọn địa bàn | Đã có; Tùng giữ khi thêm drill-down | Playwright |
| Đổi trọng số thì xếp hạng cập nhật | Ánh: điểm theo ô. Tùng: lớp lưới, so sánh | pytest + Playwright |
| Đếm điểm trong vùng đúng | Đã có (`/survey/count`, của Tú); Ánh: tìm theo vùng phục vụ | pytest |
| Phân tích vị trí bằng Marker đúng | Ánh: `locations/analyze`. Tùng: Marker | pytest + thử tay |
| WeRouting vẽ được tuyến đi bộ | Tùng: WeRouting | Thử tay (cần token) |
| Cụm điểm tách đúng khi phóng to | Tùng: gom cụm | Thử tay (cần token) |
| Đổi style không mất lớp ứng dụng | Đã có (`ensureLayers`); Tùng thêm lớp mới vào đó | Thử tay (cần token) |
| Dữ liệu ước tính và thiếu hiện rõ; nhãn "cấp tỉnh", "Cần khảo sát thêm" | Tú: `level` của chỉ tiêu. Ánh: độ tin cậy. Tùng: chú giải, lớp lưới | pytest + Playwright |
| Tốc độ (ms) | Tú: script đo thời gian phản hồi | Script |
| Tìm được khu vực và giải thích vì sao xếp trên khu vực khác | Ánh: phần đóng góp Q/A/D/C, độ nhạy | pytest |
| Đủ sáu bước tích hợp WeMap | Tùng: Marker, gom cụm, WeRouting; đã có token, map, Source + Layer, expressions, WeGeocoder, WeStyleSelector | Thử tay |
| Đăng nhập, lưu và mở lại dự án đúng trạng thái | Ánh: tài khoản, dự án. Tùng: trang | pytest + Playwright |
| Quyền truy cập dự án (401/404) | Ánh: `require_user`, dự án | pytest |
| PDF đủ nội dung và ghi nguồn | Ánh: PDF. Tùng: nút xuất kèm ảnh canvas | pytest + thử tay |
| Bản demo chạy được qua link | Tú: triển khai | Thử tay trên máy chưa cài gì |

## Mốc bàn giao

| Mốc | Ai giao | Ai nhận | Hạn |
| --- | --- | --- | --- |
| Toàn bộ hợp đồng API (bảng trên) | Tú, Ánh | Tùng (làm trên backend giả) | Ngày 1, 10:00 |
| Migration 0002 | Tú | Ánh | Ngày 1, 12:00 |
| Ranh giới 34 tỉnh, lưới 250 m | Tú | Ánh | Ngày 1, 21:00 |
| API tài khoản, API khoảng cách | Ánh | Tùng | Ngày 1, 21:00 |
| API vùng theo cấp + dân số tỉnh | Tú | Tùng (drill-down) | Ngày 2, 11:00 |
| Chỉ số Q/A/C | Tú | Ánh | Ngày 2, 14:00 |
| API lưới, API tìm kiếm | Ánh | Tùng | Ngày 2, 18:00 |
| Báo cáo thị trường và hợp đồng D null | Tú | Ánh, Tùng | Ngày 2, 21:00 |
| `locations/analyze` | Ánh | Tùng (Marker, WeRouting) | Ngày 2, 21:00 |
| API dự án | Ánh | Tùng (trang dự án) | Ngày 3, 11:00 |
| API tóm tắt khách hàng | Tú | Tùng (mục "Khách hàng") | Ngày 3, 11:00 |
| Thương hiệu OSM, nguồn và giới hạn xác minh | Tú | Ánh (kiểm chứng nội bộ) | Ngày 3, 12:00 |
| **Đóng băng code** | Cả nhóm | | **Ngày 3, 17:00** |
| Link triển khai bản cuối | Tú | Cả nhóm | Ngày 3, 20:00 |

## Cắt giảm nếu trễ

Áp dụng theo thứ tự từ trên xuống, sau buổi họp sáng ngày 2. Mục nào đã cắt thì ghi vào phần Hạn chế của báo cáo:

1. Bỏ toàn bộ việc P1.
2. Phân tích độ nhạy: chỉ chạy một lần bằng script, ghi kết quả vào báo cáo, không ghi chú trong hồ sơ ô.
3. WeRouting: chỉ giữ phần thử API và dòng ghi "bán kính, không phải thời gian di chuyển"; bỏ vẽ tuyến từ điểm hút khách.
4. Dự án không lưu danh sách so sánh, chỉ lưu Marker và trọng số.
5. PDF không có ảnh bản đồ, chỉ có số liệu và nguồn.
6. Ranh giới 34 tỉnh: dùng bản tạm, gắn nhãn "dữ liệu minh họa".

## Theo dõi

| Ngày | Người | PR đã merge | Vướng |
| --- | --- | --- | --- |
| 14/12 | Tùng | | |
| 14/12 | Ánh | | |
| 14/12 | Tú | | |
| 15/12 | Tùng | | |
| 15/12 | Ánh | | |
| 15/12 | Tú | | Pipeline Q/A/C đã nạp thử 82 ô; OSM partial nên Q/A/C null, D chưa thu thập. Đã nạp thử/lặp 8 chỉ tiêu Q&Me riêng trong market_insights, không tạo phiếu địa phương; API tóm tắt khách hàng đã có code/mẫu và được gọi thử trên DB riêng; Đã nhận diện tag thương hiệu cho 22/141 cafe, chuẩn bị 7 nhóm ID ứng viên, giữ ID/bằng chứng xác minh; 151 test backend qua. Chưa tích hợp điểm S/API lưới, giao diện khách hàng của Tùng hoặc kiểm chứng chuỗi của Ánh. |
| 16/12 | Tùng | | |
| 16/12 | Ánh | | |
| 16/12 | Tú | | |
