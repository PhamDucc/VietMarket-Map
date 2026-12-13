# Worklog: 3 ngày nước rút (14–16/12/2026)

Phân chia việc còn lại của [PLAN.md](PLAN.md) cho 5 thành viên. Mục tiêu là **nộp báo cáo tuần 5 ngày 16/12** với đủ các mục ⭐ của nghiệm thu. Báo cáo tuần 3 và tuần 4 đã quá hạn nên hoàn thiện cùng đợt này.

**Xuất phát điểm (13/12):** đã xong Giai đoạn 0, gồm hai ứng dụng `backend/` và `frontend/`, migration 0001, CI, test, và README. Bản đồ chưa được thử với token WeMap thật. Database trên máy đang là dữ liệu DEMO.

## Nguyên tắc 3 ngày

1. **Ưu tiên theo mức.**
   - **P0** phải có để nghiệm thu.
   - **P1** nên có.
   - **P2** chỉ làm nếu còn thời gian.

   Hết ngày 2 mà P0 chưa xong thì bỏ P1 và P2 (xem mục [Cắt giảm](#cắt-giảm-nếu-trễ)).
2. **Không bịa số liệu.** Ô `[ ]` trong báo cáo chỉ điền khi đã có kết quả chạy thật hoặc phiếu thật. Chưa có thì ghi "chưa đo" hoặc "đang thu", và nêu trong phần vướng mắc.
3. **Mỗi việc một nhánh, một PR nhỏ.**
   - Đặt tên nhánh `feature/<việc>` hoặc `fix/<lỗi>`.
   - PR cần CI xanh và một người duyệt.
   - Người duyệt mặc định: Tùng duyệt PR backend, Ánh duyệt PR frontend, Đăng duyệt PR tài liệu.
4. **Giữ đúng kiến trúc.**
   - Nghiệp vụ và SQL nằm ở `backend/`.
   - `frontend/` chỉ hiển thị.
   - JavaScript chỉ có trong `frontend/app/static/js/map.js`.
   - Schema chỉ đổi qua migration mới.
5. **Xong việc nào thì cập nhật việc đó:** đánh dấu trong `PLAN.md` và `docs/reports/mapping-bao-cao.md`. Riêng báo cáo nằm trong file của nhóm, không có trên GitHub.

## Lịch họp ngắn (15 phút, online)

| Giờ | Ngày 1 (T2 14/12) | Ngày 2 (T3 15/12) | Ngày 3 (T4 16/12) |
| --- | --- | --- | --- |
| 08:30 | Chốt phạm vi + hợp đồng API (mục [Hợp đồng](#hợp-đồng-phải-chốt-sáng-ngày-1)) | Ai vướng gì, có cần cắt P1 không | Đóng băng tính năng lúc 12:00 |
| 21:00 | Merge migration 0002 + dữ liệu Cầu Giấy | Merge điểm theo ô + Marker + tài khoản | Rà báo cáo, nộp |

## Tổng quan phân công

Việc được chia sao cho **mỗi người khoảng 32–35 giờ trong 3 ngày (10–12 giờ/ngày)**. Số giờ ghi ở từng việc là ước lượng để cân tải, không phải định mức. Ai xong sớm thì nhận việc P1 của người đang chậm nhất (xem bảng theo dõi ở cuối).

| Người | Vai trò chính | Ngày 1 (14/12) | Ngày 2 (15/12) | Ngày 3 (16/12) | Tổng |
| --- | --- | --- | --- | --- | --- |
| **Trần Quang Tùng** | PostGIS, pipeline, triển khai | Migration 0002; thu hẹp BBOX về Cầu Giấy; ranh giới 34 tỉnh; lưới 250 m (~11h) | Chỉ số Q/A/C theo ô; API `locations/analyze`; tìm theo vùng phục vụ; API khoảng cách (~12h) | Triển khai có HTTPS; CI; hỗ trợ sửa lỗi (~9h) | ~32h |
| **Chu Đức Ánh** | Backend nghiệp vụ | Điểm theo ô (percentile rank) + độ tin cậy + độ nhạy (~10h) | API lưới; tìm theo tiêu chí; tài khoản JWT + 403 (~12h) | Dự án; PDF; kiểm chứng chuỗi; năm/đơn vị/nguồn từng chỉ tiêu (~11,5h) | ~33,5h |
| **Phạm Trung Đức** | Giao diện, `map.js` | Thử token thật; chú giải; 34 tỉnh + drill-down; gom cụm (~10,5h) | Lớp lưới theo S; Marker; so sánh ô; kết quả tìm kiếm (~13h) | Trang tài khoản, gói, dự án, nút PDF; e2e; ảnh chụp; sửa lỗi (~11h) | ~34,5h |
| **Lê Đình Tú** | Khảo sát, WeRouting, luồng quyết định | Phát khảo sát; thử WeRouting; reverse geocoding (~10h) | Pipeline khảo sát + chỉ số D; WeRouting; bộ lọc năm/nguồn; công cụ đo khoảng cách (~12h) | Bảng kết quả khảo sát; luồng 4 bước; mô hình kinh doanh; slide; user guide (~11,5h) | ~33,5h |
| **Nguyễn Hải Đăng** | Dữ liệu, kiểm thử, báo cáo | Thực địa; cửa hàng chuỗi; dân số 34 tỉnh (tra + nạp); API key; sửa câu chữ báo cáo (~11h) | Báo cáo tuần 3 + 4; 10 ca kiểm thử; 7 nguồn × 7 tiêu chí; tài liệu tham khảo (~12h) | Nghiệm thu; video; báo cáo tuần 5 (~11,5h) | ~34,5h |

**Những thay đổi so với bản trước (để cân tải):**

- Từ Đức sang Tú: bộ lọc năm/nguồn, công cụ đo khoảng cách, luồng 4 bước.
- Từ Ánh sang Tú: danh sách "Xác minh", vì việc này đi cùng luồng 4 bước.
- Từ Tùng sang Đăng: nạp dân số 34 tỉnh bằng lệnh có sẵn `pipelines.run population`.
- Từ Đăng sang Tú: `docs/user-guide.md`.
- Dời sang ngày 2 của Đăng: đánh giá 7 nguồn và tài liệu tham khảo, cho ngày 1 bớt nặng.

Tú và Đức cùng sửa `map.js`. Để tránh xung đột, Tú tách việc thành PR nhỏ và rebase lên nhánh của Đức trước khi mở PR; Đức là người duyệt các PR đụng `map.js`.

## Hợp đồng phải chốt sáng ngày 1

Chốt trong buổi họp 08:30 ngày 1 để mọi người làm song song mà không chờ nhau. Ghi kết quả vào PR migration 0002.

| Hợp đồng | Người chốt | Nội dung |
| --- | --- | --- |
| Schema 0002 | Tùng | `grid_cell(cell_id, geo_code, geom)`; `survey_response` khớp 11 câu hỏi; `pois` thêm `brand`, `verify_status`; `indicator_values` thêm `quality_flag`. Tài khoản (`users`, `subscriptions`, `projects`) để ở migration 0003 của Ánh. Tên bảng: giữ số nhiều như 0001 và sửa câu trong báo cáo (đã ghi ở mapping mục "Chỗ báo cáo cần sửa") |
| Lưu chỉ số theo ô | Tùng + Ánh | Q, A, C (và D khi có) ghi vào `indicator_values` với `geo_code = cell_id` và `indicator_id` lần lượt là `q_raw`, `a_raw`, `c_raw`, `d_raw`, để `scoring.py` đọc một chỗ |
| API lưới | Ánh | `GET /api/v1/grid?weights=` trả GeoJSON ô kèm `score`, `confidence_label`, `needs_survey`; `GET /api/v1/grid/{cell_id}/profile` |
| API vị trí | Tùng | `POST /api/v1/locations/analyze {lng, lat}` trả số quán trong 400/800 m, quán gần nhất và khoảng cách, số trường, văn phòng, điểm xe buýt trong 400 m, dân số ước tính trong 400 m, ô chứa điểm (S, tin cậy) |
| Tài khoản | Ánh + Đức | Backend cấp JWT. Frontend giữ JWT trong cookie `HttpOnly` và gửi kèm header `Authorization` khi gọi backend (`api_client.py`). Đức dựng giao diện theo backend giả cho tới khi API xong |

---

## Việc chung (cả nhóm, sáng ngày 1, trước 10:00)

- [ ] **P0. Mỗi người clone repo và chạy được hệ thống** theo README: `docker compose up -d --build`, mở giao diện, chạy `make test` hoặc lệnh tương đương. Ai đang giữ database cũ (tạo trước khi dùng Alembic) thì chạy `docker compose down -v` rồi nạp lại. Đăng ghi số `[x]/5` cho báo cáo tuần 3.
- [ ] **P0. Rà và đánh dấu các mục PLAN đã có trong code nhưng chưa tick**, mỗi người kiểm tra phần của mình và chỉ tick khi đã chạy thử:
  - Ánh: tìm theo tên, mã, không dấu (tuần 1 mục 4.2); 3.4 `regions`, `profile`, `pois` và test integration; giải thích điểm.
  - Đức: token qua `window.APP_CONFIG`, circle layer theo `category`, WeGeocoder, thêm lại layer sau `style.load`, vẽ vùng khảo sát và đếm (cần token thật).
- [ ] **P0. Chốt phạm vi** (PLAN 3.1): đồ uống mang đi, phường Cầu Giấy, khách 18–35, lưới 250 m, toàn quốc 34 tỉnh. Ghi vào báo cáo tuần 3.
- [ ] **P0. Chốt câu chuyện demo** (báo cáo tuần 5 mục 5, bước 1): mức ngân sách của chủ quán, và số dự án tối đa của gói Pro (tuần 5 mục 2).

## Chi tiết từng người

Mỗi việc ghi: mức ưu tiên, số giờ ước lượng, file chính, và **xong khi** (tiêu chí kiểm tra được).

### Trần Quang Tùng (~32h)

**Ngày 1 (~11h)**

- [ ] **P0 (~3h). Migration `0002`** (`backend/alembic/versions/0002_*.py`) theo hợp đồng ở trên; có `downgrade` và chỉ mục GIST. Bổ sung luôn các trường còn thiếu của PLAN 3.3:
  - `pois`: `price_range`, `open_hours`;
  - `sources`: `accessed_at`;
  - `indicator_values`: `geography_version`.
  *Xong khi:* chạy được `alembic upgrade head` rồi `downgrade -1` mà không lỗi; test backend vẫn xanh. **Merge trước 12:00** để Ánh và Tú dùng.
- [ ] **P0 (~2h). Thu hẹp phạm vi về phường Cầu Giấy** (PLAN 3.1): đổi `BBOX` mặc định trong `docker-compose.yml`; kiểm tra ranh giới phường Cầu Giấy sau sắp xếp 2025 trong dữ liệu OSM.
  *Xong khi:* đã nạp lại bằng `pipelines.run osm` và chạy lại `pipelines.run worldpop` cho phường (nhãn `modeled`); số quán, trường, văn phòng, điểm xe buýt thật đã ghi vào `docs/data-sources.md`. Gửi bảng số bản ghi cho Đăng.
- [ ] **P0 (~3h). Ranh giới 34 tỉnh** (`backend/pipelines/extract/admin_boundaries.py`, cấp `tinh`). Chưa có nguồn với giấy phép rõ ràng thì nạp bản tạm và gắn nhãn "dữ liệu minh họa", để Đức làm drill-down. Điền `parent_code` của phường là mã tỉnh, và điền `valid_from`. Gửi Đăng danh sách `geo_code` của 34 tỉnh để Đăng nạp dân số.
- [ ] **P0 (~3h). Lưới 250 m** (`backend/pipelines/transform/grid.py`): tạo ô trong hệ UTM 48N, đổi về EPSG:4326, ghi vào `grid_cell`, chạy bằng `pipelines.run grid`.
  *Xong khi:* có số ô thật, và unit test kiểm tra kích thước ô xấp xỉ 250 m.

**Ngày 2 (~12h)**

- [ ] **P0 (~5h). Chỉ số theo ô** (PLAN 4.1), dùng `::geography`:
  - Q: dân số WorldPop trong ô, cộng số trường và văn phòng trong 400 m;
  - A: khoảng cách tới điểm xe buýt gần nhất, và tới trục đường chính nếu đã nạp đường;
  - C: số quán trong 400 m, có trọng số theo khoảng cách.
  *Xong khi:* integration test trên dữ liệu mẫu cho ra số khớp với đếm tay.
- [ ] **P0 (~3h). `POST /api/v1/locations/analyze`** (endpoint → service → repository, kèm schema).
  *Xong khi:* có integration test, và số quán trong 400 m khớp với đếm tay (ca kiểm thử 5).
- [ ] **P0 (~2h). Tìm kiếm theo vùng phục vụ** (PLAN 4.3): `POST /api/v1/search/area {lng, lat, radius_m}` hoặc nhận đa giác, trả các ô nằm trong vùng kèm S, dùng `ST_DWithin`/`ST_Within` trên `geography`. Dùng chung repository với `locations/analyze`.
- [ ] **P1 (~0,5h). Đo khoảng cách đường thẳng** (tuần 1 mục 2): `GET /api/v1/distance?from=lng,lat&to=lng,lat`, dùng `ST_Distance` trên `geography`, để Tú làm công cụ đo.
- [ ] **P1 (~1,5h).** Nạp trục đường chính từ OSM cho chỉ số A, nếu chưa có.

**Ngày 3 (~9h)**

- [ ] **P0 (~5h). Triển khai** (PLAN 5.6):
  - chọn nền tảng có HTTPS;
  - dùng image build từ hai `Dockerfile`, bỏ `--reload` và bind mount;
  - đặt `JWT_SECRET`, `DATABASE_URL` trên nền tảng, không để trong repo;
  - giới hạn token WeMap theo tên miền demo.
  *Xong khi:* mở link trên máy chưa cài gì và đi hết kịch bản demo. **Link có trước 10:00.**
- [ ] **P0 (~1h).** Kiểm tra CI xanh trên GitHub; bật bảo vệ nhánh `main` (nếu là chủ repo, hoặc nhờ chủ repo).
- [ ] **P0 (~3h).** Sửa lỗi backend phát sinh từ kiểm thử của Đăng; nạp dữ liệu thật lên server triển khai.

### Chu Đức Ánh (~33,5h)

**Ngày 1 (~10h)**

- [ ] **P0 (~4h). Điểm theo ô** (`backend/app/services/scoring.py`, PLAN 4.2):
  - chuẩn hóa bằng **percentile rank** 0–100, thay cho min-max;
  - công thức `S = 0,30Q + 0,25A + 0,25D − 0,20C`, trọng số lấy theo người dùng truyền vào;
  - trả về phần đóng góp của từng chỉ số.
  Viết unit test trước; phần này không cần DB.
- [ ] **P0 (~3h). Độ tin cậy** (`backend/app/services/confidence.py`):
  - xét 4 tiêu chí: số phiếu khảo sát, % quán đã xác minh trong 400 m, độ mới của dữ liệu, số chỉ số ước tính;
  - xếp loại Cao / Trung bình / Thấp;
  - ô không có phiếu thì hạ độ tin cậy, **không coi D = 0**;
  - gắn nhãn "Cần khảo sát thêm" cho ô nằm trong top 20% theo S nhưng có độ tin cậy thấp.
  *Xong khi:* unit test qua cho cả hai việc trên.
- [ ] **P1 (~1,5h).** Phân tích độ nhạy: đổi mỗi trọng số ±10 điểm phần trăm, đếm số ô trong top 10 giữ nguyên hạng.
- [ ] **P0 (~1,5h).** Rà các mục PLAN đã có của mình (tìm kiếm không dấu, API 3.4, giải thích điểm) và tick; duyệt PR migration 0002 của Tùng.

**Ngày 2 (~12h)**

- [ ] **P0 (~4h). API lưới** `GET /api/v1/grid`, `GET /api/v1/grid/{cell_id}/profile`, cùng `POST /api/v1/scoring/rank` cho cấp ô. Đọc chỉ số do Tùng ghi.
  *Xong khi:* có integration test, đã thêm hàm vào `frontend/app/api_client.py`, và đã thêm route vào backend giả trong `frontend/tests/unit/test_routes.py`.
- [ ] **P0 (~2h). Tìm kiếm theo tiêu chí** (PLAN 4.3): `GET /api/v1/search/cells?min_score=&max_competitors=&school_within=`. Kết quả luôn ghi năm, cấp dữ liệu và nguồn; không có kết quả thì báo rõ. Thêm hàm vào `api_client.py` để Đức làm partial.
- [ ] **P0 (~6h). Tài khoản** (PLAN 5.2):
  - migration `0003` gồm `users`, `subscriptions`, `projects`;
  - `core/security.py` dùng bcrypt hoặc argon2 và JWT;
  - các API `POST /auth/register`, `POST /auth/login`, `GET /auth/me`;
  - dependency `require_plan("pro")` gắn vào phân tích vị trí, so sánh, lưu dự án, xuất PDF.
  *Xong khi:* test cho ra 403 với tài khoản miễn phí và 200 với tài khoản Pro. Form đăng nhập và các form POST có chống CSRF (phối hợp với Đức ở frontend).

**Ngày 3 (~11,5h)**

- [ ] **P0 (~3h). Lưu và mở lại dự án:** CRUD `/api/v1/projects`, chỉ chủ dự án truy cập được (PLAN 5.3). Giới hạn số dự án theo gói: gói Pro tối đa N dự án, với N do nhóm chốt; vượt quá thì trả lỗi rõ ràng (tuần 5 mục 2).
- [ ] **P0 (~4,5h). Xuất PDF** `GET /api/v1/projects/{id}/report.pdf`:
  - dùng WeasyPrint với mẫu `backend/app/reports/report.html`, và thêm các thư viện hệ thống WeasyPrint cần vào `backend/Dockerfile`;
  - nội dung PDF gồm ảnh bản đồ do frontend gửi lên, số liệu vị trí, S và phần đóng góp, độ tin cậy, nhãn "ước tính", nguồn, © WeMap, © OpenStreetMap, và câu "không phải khuyến nghị đầu tư".
- [ ] **P0 (~2h). Kiểm chứng chuỗi** (PLAN 4.8), dùng dữ liệu Đăng thu được:
  - tạm loại cửa hàng chuỗi khỏi lớp đối thủ rồi tính lại S;
  - đo % cửa hàng chuỗi nằm trong top 20% số ô, so với mốc ngẫu nhiên 20%.
  Gửi kết quả thật cho Đăng.
- [ ] **P1 (~2h). Năm, đơn vị, nguồn cho từng chỉ tiêu** (PLAN 3.4, tuần 1 mục 3):
  - trả kèm năm, đơn vị, nguồn trong `profile`;
  - gắn cờ khi một bảng trộn số liệu khác năm hoặc khác cấp;
  - trả nhãn "cấp tỉnh" cho chỉ tiêu chỉ có ở cấp tỉnh;
  - chỉ tiêu ước tính trả kèm cấp dữ liệu, và khoảng tin cậy nếu nguồn có (tuần 2 mục 2.3).
  Mục đích là để giao diện không trộn số mà không báo.
- [ ] **P2.** VNPay sandbox. Mặc định **không làm**; ghi "Không làm do thời gian".

### Phạm Trung Đức (~34,5h)

**Ngày 1 (~10,5h)**

- [ ] **P0 (~1,5h). Thử bản đồ với token thật** (mục còn mở của Giai đoạn 0):
  - rê chuột, click chọn phường, vẽ vùng khảo sát, đổi style;
  - kiểm tra lớp không mất sau khi đổi style;
  - kiểm tra tab Console không có lỗi;
  - rà và tick các mục PLAN đã có: token qua `window.APP_CONFIG`, circle layer theo `category`, WeGeocoder, `style.load`, vẽ vùng.
  *Xong khi:* đã đánh dấu các mục trong `PLAN.md`; ghi phiên bản WeMap GL JS đã kiểm tra (0.0.4) cho báo cáo tuần 4 (PLAN 4.5).
- [ ] **P0 (~2h). Chú giải và cách tô màu** (tuần 1 mục 2, mục 3):
  - chú giải ghi đơn vị, năm và nguồn của lớp đang tô;
  - bán kính điểm nội suy theo zoom (`interpolate`), màu điểm theo `match` trên `category`;
  - không tô chỉ tiêu cấp tỉnh cho từng phường;
  - chỉ tiêu chỉ có ở cấp tỉnh thì ghi nhãn "cấp tỉnh".
- [ ] **P0 (~4h). Lớp 34 tỉnh và drill-down** (PLAN 3.5, tuần 1 mục 2):
  - tô tỉnh theo dân số;
  - click tỉnh thì `flyTo` tới tỉnh và nạp hồ sơ;
  - nút "lên một cấp" để quay về cấp trên.
  Dùng `GET /api/v1/regions?level=tinh`.
- [ ] **P1 (~3h). Gom cụm điểm** (PLAN 4.7):
  - source khai báo `cluster: true`;
  - layer cụm và layer số lượng;
  - click cụm thì gọi `getClusterExpansionZoom`;
  - thêm lại layer sau khi đổi style.

**Ngày 2 (~13h)**

- [ ] **P0 (~4h). Lớp lưới tô theo S** (PLAN 4.4):
  - chú giải thang 0–100;
  - ô có độ tin cậy thấp vẽ viền nét đứt kèm nhãn "Cần khảo sát thêm";
  - partial hồ sơ ô.
  Kéo thanh trượt trọng số thì `map.js` tô lại lưới. Làm trước với backend giả, khi API của Ánh xong thì nối vào.
- [ ] **P0 (~4h). Marker kéo thả** (PLAN 4.5):
  - sự kiện `dragend` gọi `/ui/locations/analyze`, route này chuyển sang API của Tùng;
  - vẽ hai vòng 400 m và 800 m;
  - Popup dùng `setDOMContent`;
  - nút mở hồ sơ ở cột phải;
  - kết quả WeGeocoder ghi nguồn "WeMap"; người dùng kéo Marker để hiệu chỉnh khi geocoder đặt sai vị trí (tuần 2 mục 1.5);
  - đặt `preserveDrawingBuffer: true` khi khởi tạo map, để xuất PDF chụp được canvas.
- [ ] **P0 (~2,5h). So sánh tối đa 5 ô** (PLAN 4.4): partial so sánh ở cấp ô, cập nhật ngay khi kéo trọng số. Mở rộng từ bảng so sánh phường đang có.
- [ ] **P0 (~2,5h). Partial kết quả tìm kiếm theo tiêu chí và theo vùng phục vụ**, dùng API của Ánh và Tùng; click kết quả thì bay tới ô.

**Ngày 3 (~11h)**

- [ ] **P0 (~5h). Các trang tài khoản và dự án:**
  - `templates/auth/` (đăng ký, đăng nhập), `templates/billing/` (`/pricing`), trang `/projects`;
  - mở dự án khôi phục đúng Marker, trọng số và danh sách so sánh;
  - nút "Xuất PDF" gửi kèm ảnh canvas.
- [ ] **P0 (~3h).** Cập nhật e2e Playwright cho phần mới; chạy test frontend với backend thật và để tất cả xanh.
- [ ] **P0 (~1h). Ảnh chụp** gửi Đăng, chụp với dữ liệu thật và không có banner DEMO:
  - tuần 3: ảnh 1 là Việt Nam tô theo dân số; ảnh 2 là Cầu Giấy với lớp điểm và hồ sơ;
  - tuần 4: ảnh 3–5 là lưới, so sánh, Marker; ảnh 6 (WeRouting) do Tú chụp;
  - tuần 5: ảnh 7 là trang gói, danh sách dự án và PDF.
- [ ] **P1 (~2h).** Sửa lỗi giao diện từ kiểm thử của Đăng.

### Lê Đình Tú (~33,5h)

**Ngày 1 (~10h)**

- [ ] **P0 (~6h). Phát khảo sát** (PLAN 3.8):
  - hoàn thiện `docs/survey/questionnaire.md` gồm 11 câu, câu 1 là đồng ý tham gia, không thu thông tin định danh;
  - câu 3 cho chọn mốc hoặc ô trên bản đồ để quy về `cell_id`;
  - viết `docs/survey/codebook.md`;
  - phát online và phỏng vấn trực tiếp quanh Cầu Giấy.
  Mục tiêu ≥ 100 phiếu, nhưng **ghi đúng số phiếu thực tế thu được**.
- [ ] **P0 (~1,5h). Thử WeRouting `foot` và `car`** (PLAN 3.7): API có trả vùng theo thời gian không? Ghi kết quả. Nếu không có, xác nhận dùng bán kính 400/800 m và giao diện ghi rõ "bán kính, không phải thời gian di chuyển". Ghi lại giới hạn lượt gọi WeMap nếu gặp, cho mục vướng mắc tuần 4.
- [ ] **P1 (~2,5h). Reverse geocoding:** tìm cách gọi API geocoding của WeMap, vì bundle 0.0.4 không có `reverseGeocode`. Nếu gọi được thì thêm route proxy ở frontend để Popup của Marker hiện địa chỉ; nếu không thì ghi hạn chế.

**Ngày 2 (~12h)**

- [ ] **P0 (~4h). Nạp khảo sát** (PLAN 4.9):
  - pipeline `pipelines.run survey` đọc CSV rồi ghi vào `survey_response`;
  - chỉ số D theo ô = số phiếu ở ô và các ô kề × tỷ lệ mua ≥ 3 lần/tuần;
  - ghi D vào `indicator_values` với nhãn `survey`.
  Phiếu còn ít thì vẫn nạp và để độ tin cậy phản ánh điều đó. Chỉ tiêu từ khảo sát phải ghi **cỡ mẫu và cách chọn mẫu** (trong `quality_flag` hoặc ghi chú nguồn) để hồ sơ hiển thị được (tuần 1 mục 3).
- [ ] **P0 (~3,5h). WeRouting trong hồ sơ vị trí** (PLAN 4.6):
  - thêm control profile `foot` trong `map.js`;
  - hồ sơ liệt kê 3 điểm hút khách gần nhất, bấm vào thì vẽ tuyến đi bộ;
  - ghi rõ điểm đầu và điểm cuối đặt được bằng mã hay phải chọn trên control;
  - ghi chú trong hồ sơ: điểm S vẫn dùng bán kính đường thẳng vì giới hạn của API;
  - chụp ảnh 6 (tuyến đi bộ) gửi Đăng.
- [ ] **P1 (~2,5h). Bộ lọc năm và nguồn** (tuần 1 mục 4.1): cột trái cho chọn năm và nguồn của chỉ số đang tô; trộn khác năm hoặc khác cấp thì hiện cảnh báo (dùng cờ do Ánh trả). Hiện mỗi chỉ tiêu chỉ có một kỳ, nên "xu hướng" trong hồ sơ ghi "chưa có dữ liệu nhiều kỳ" và đưa vào phần Hạn chế.
- [ ] **P1 (~2h). Công cụ đo khoảng cách đường thẳng** (tuần 1 mục 2): click 2 điểm trên bản đồ, gọi `/api/v1/distance` của Tùng, hiện kết quả. `map.js` không tự tính khoảng cách.

**Ngày 3 (~11,5h)**

- [ ] **P0 (~2,5h). Bảng kết quả khảo sát** từ phiếu thật:
  - tỷ lệ sinh viên / người đi làm;
  - tỷ lệ mua ≥ 3 lần/tuần;
  - khung giờ mua;
  - giá thường trả và giá tối đa (trung vị);
  - 3 yếu tố quan trọng nhất;
  - quãng đường đi bộ (trung vị), so với 400 m. Nếu lệch nhiều, báo cả nhóm để quyết định có đổi bán kính mặc định không.
- [ ] **P1 (~3h). Luồng 4 bước** (tuần 1 mục 4.3):
  - thanh bước Chọn → Khám phá → So sánh → Xác minh (template + HTMX);
  - bước "Chọn" hiển thị lựa chọn cố định: đồ uống mang đi, khách 18–35, ngân sách;
  - bước "Xác minh": backend trả danh sách giả thuyết cần kiểm tra trong hồ sơ ô, sinh từ độ tin cậy và dữ liệu thiếu. Ví dụ: "chưa có phiếu khảo sát ở ô này", "x/y quán chưa xác minh".
- [ ] **P0 (~1,5h). `docs/business-model.md`** (PLAN 5.1): 3 gói Miễn phí / Pro / Doanh nghiệp, giá đề xuất, ghi rõ "giá chưa kiểm chứng".
- [ ] **P0 (~3h). Slide:** bài toán, kiến trúc (lấy từ `docs/architecture.md`), tích hợp WeMap, mô hình điểm, kết quả, mô hình kinh doanh.
- [ ] **P1 (~1,5h). `docs/user-guide.md`**: các bước phân tích một khu vực, có ảnh minh họa (lấy ảnh từ Đức).

### Nguyễn Hải Đăng (~34,5h)

**Ngày 1 (~11h)**

- [ ] **P0 (~5h). Xác minh quán thực địa** ở phường Cầu Giấy (PLAN 3.6), dùng danh sách quán sau khi Tùng nạp lại. Ghi `verify_status` theo từng quán; đếm `[x]/[y]` quán đã xác minh và số tuyến phố đã đi. Đi cùng chuyến phỏng vấn khảo sát của Tú nếu tiện.
- [ ] **P1 (~1h).** Khi đi thực địa, bổ sung thủ công những trường, văn phòng, điểm xe buýt mà OSM còn thiếu (tuần 3 mục 6, cột "bổ sung thủ công"). Ghi số điểm đã bổ sung.
- [ ] **P0 (~1,5h). Thu cửa hàng chuỗi** (PLAN 4.8): 2–3 chuỗi trong phường, lấy từ thẻ OSM `brand` cộng với thực địa, lưu CSV cho Ánh.
- [ ] **P0 (~2h). Dân số 34 tỉnh** (PLAN 3.6):
  - tra số của Cục Thống kê (kỳ mới nhất có công bố);
  - điền theo `geo_code` do Tùng gửi;
  - nạp bằng lệnh có sẵn `docker compose exec backend python -m pipelines.run population <file.csv> --status observed`, cột `source_note` ghi rõ nguồn.
  *Xong khi:* bản đồ cấp tỉnh tô được theo dân số; Đức dùng được trước 21:00.
- [ ] **P0 (~1h). API key WeMap** (PLAN 3.2):
  - ghi ngày gửi yêu cầu, ngày WeMap phản hồi, ngày chạy thử;
  - ghi điều kiện sử dụng: giới hạn lượt gọi, tên miền, bản quyền hiển thị;
  - xác nhận key chỉ nằm trong `.env` và được chia sẻ qua kênh riêng;
  - điền các ô còn trống của nội dung yêu cầu gửi WeMap: tên giảng viên hướng dẫn, tên miền demo (lấy từ Tùng), ngày bảo vệ.
- [ ] **P0 (~0,5h). Sửa câu chữ báo cáo cho khớp kiến trúc hai ứng dụng** (cây thư mục tuần 3 đã sửa ngày 13/12):
  - tuần 2 mục 1.1: "Backend Python đọc token…" sửa thành frontend đọc token và chèn vào `window.APP_CONFIG`;
  - tuần 3 mục 1: đường dẫn `static/js/map.js` sửa thành `frontend/app/static/js/map.js`;
  - tuần 5 mục 2: mẫu `templates/report.html` sửa thành `backend/app/reports/report.html`.

**Ngày 2 (~12h)**

- [ ] **P0 (~4h). Hoàn thiện báo cáo tuần 3 và tuần 4:**
  - điền ô `[ ]` bằng số liệu thật lấy từ mọi người;
  - dán ảnh chụp, **không chụp khi còn banner DỮ LIỆU DEMO**;
  - điền bảng phân công và mục vướng mắc.
- [ ] **P0 (~3,5h). Chạy 10 ca kiểm thử** (PLAN 4.10) trên bản mới nhất; ghi Đạt / Chưa và thời gian phản hồi API (ms) đo thật. Lỗi tìm được thì mở issue trên GitHub, gán cho người phụ trách.
- [ ] **P0 (~2,5h). `docs/data-sources.md`:** đánh giá 7 nguồn mức 1/2 theo 7 tiêu chí: cấp địa lý, kỳ, phương pháp, giấy phép, tự động hóa, độ phủ, mức phù hợp. Rà lại nguồn và giấy phép trong bảng `sources` (PLAN 5.7).
- [ ] **P1 (~2h). Tài liệu tuần 1–2 và tham khảo:**
  - điền đường dẫn cho tài liệu tham khảo [1]–[11];
  - đối chiếu số 34 tỉnh, 3.321 xã với nguồn chính thức;
  - sửa các câu báo cáo trong mục "Chỗ báo cáo cần sửa" của `mapping-bao-cao.md`;
  - điền cột "Kết quả" trong bảng phân công tuần 1 và tuần 2;
  - kiểm tra đường dẫn tài liệu tham khảo [12]–[18] ở tuần 5; bỏ [17] Turf.js vì mã không dùng.

**Ngày 3 (~11,5h)**

- [ ] **P0 (~2,5h). Nghiệm thu 11 tiêu chí** (PLAN 5.8) trên link triển khai của Tùng; nêu lý do với tiêu chí chỉ đạt một phần.
- [ ] **P0 (~3,5h). Video demo 3–5 phút** theo kịch bản 12 bước. Quay sau 12:00, khi đã đóng băng tính năng.
- [ ] **P0 (~5,5h). Báo cáo tuần 5 và báo cáo tổng kết:**
  - top 3 ô có điểm cao nhất;
  - 2–3 phát hiện từ khảo sát (lấy từ Tú);
  - kết quả kiểm chứng chuỗi (lấy từ Ánh);
  - tỷ lệ đóng góp từng thành viên, cả nhóm thống nhất;
  - mục **Hạn chế và hướng phát triển**: các việc "Ngoài phạm vi" trong PLAN (bảng đối chiếu cũ–mới và tìm theo tên cũ, vùng 5–10–15 phút theo thời gian thật, các lớp ưu tiên 2–3, nhiều ngành và địa bàn), cộng mọi mục bị cắt giảm.

---

## Đối chiếu với PLAN.md

Mọi mục chưa tick trong PLAN đều có người phụ trách:

| Mục PLAN | Người |
| --- | --- |
| Giai đoạn 0: thử token thật · bảo vệ nhánh · DB cũ `down -v` | Đức · Tùng · cả nhóm |
| Tuần 1–2, bản đồ: 3 mức thu phóng, lên một cấp | Đức (giao diện), Tùng (ranh giới tỉnh) |
| Tuần 1–2, bản đồ: chú giải, `interpolate`/`match`, `style.load`, vẽ vùng | Đức |
| Tuần 1–2, bản đồ: khoảng cách đường thẳng | Tùng (API), Tú (công cụ) |
| Tuần 1–2, bản đồ: đồng bộ bản đồ với số liệu | Đăng (ca kiểm thử 2) |
| Tuần 1–2, bản đồ: sửa câu `addInteraction` trong báo cáo | Đăng |
| Tuần 1–2, dữ liệu: đủ trường chỉ tiêu | Tùng (migration 0002) |
| Tuần 1–2, dữ liệu: cỡ mẫu khảo sát | Tú |
| Tuần 1–2, dữ liệu: nhãn "cấp tỉnh" | Ánh (API), Đức (hiển thị) |
| Tuần 1–2, dữ liệu: 7 nguồn × 7 tiêu chí | Đăng |
| Tuần 1–2, tìm kiếm: tên, mã, không dấu | Ánh (rà và tick) |
| Tuần 1–2, tìm kiếm: tên cũ | Đăng (ghi vào hạn chế) |
| Tuần 1–2, tìm kiếm: không trộn năm/cấp | Ánh |
| Tuần 1–2, luồng 4 bước | Tú |
| Tuần 1–2, giải thích điểm, nhãn "khảo sát tiếp" | Ánh |
| Tuần 1–2, tài liệu: tham khảo [1]–[11], 34 tỉnh, cột "Kết quả" | Đăng |
| 3.1 Phạm vi · ranh giới Cầu Giấy · BBOX | Cả nhóm · Tùng · Tùng |
| 3.2 API key WeMap | Đăng |
| 3.3 Lược đồ | Tùng |
| 3.4 API prototype v0 | Ánh |
| 3.5 Bản đồ v0 | Đức |
| 3.6 Nạp dữ liệu: ranh giới, WorldPop, OSM · dân số tỉnh | Tùng · Đăng |
| 3.6 Nạp dữ liệu: thực địa | Đăng |
| 3.7 Vùng tiếp cận | Tú |
| 3.8 Khảo sát | Tú |
| 3.9, 4.11 Báo cáo tuần 3, 4 | Đăng |
| 4.1 Lưới + chỉ số | Tùng (D: Tú) |
| 4.2 Điểm + tin cậy + độ nhạy | Ánh |
| 4.3 Tìm kiếm: theo tiêu chí | Ánh |
| 4.3 Tìm kiếm: theo vùng phục vụ | Tùng |
| 4.3 Tìm kiếm: giao diện | Đức |
| 4.4 Ba cột + so sánh ô | Đức |
| 4.5 Marker | Tùng (API), Đức (`map.js`), Tú (reverse geocoding) |
| 4.6 WeRouting | Tú |
| 4.7 Gom cụm | Đức |
| 4.8 Kiểm chứng chuỗi | Đăng (dữ liệu), Ánh (tính) |
| 4.9 Khảo sát sơ bộ | Tú |
| 4.10 Kiểm thử | Đăng |
| 5.1 Mô hình kinh doanh | Tú |
| 5.2 Tài khoản + 403 + CSRF | Ánh (backend), Đức (trang) |
| 5.3 Dự án | Ánh, Đức |
| 5.4 PDF | Ánh, Đức |
| 5.5 VNPay | Ánh (mặc định không làm) |
| 5.6 Triển khai + CI | Tùng |
| 5.7 Sửa lỗi · rà nguồn | Cả nhóm · Đăng |
| 5.8 Nghiệm thu | Đăng |
| 5.9 User guide | Tú |
| 5.9 Video | Đăng |
| 5.9 Slide | Tú |
| 5.9 Top 3, phát hiện, báo cáo tổng kết | Đăng |
| Ngoài phạm vi → Hạn chế | Đăng |

Các yêu cầu có trong file nội dung báo cáo nhưng **không có trong PLAN.md**, bổ sung ngày 13/12:

| Yêu cầu trong báo cáo | Vị trí trong báo cáo | Người |
| --- | --- | --- |
| Bộ lọc năm và nguồn; "xu hướng" trong hồ sơ | Tuần 1 mục 4.1 | Tú (ghi hạn chế: Đăng) |
| Cấp dữ liệu và khoảng tin cậy cho chỉ tiêu ước tính | Tuần 2 mục 2.3 | Ánh |
| Geocoder ghi nguồn, cho người dùng hiệu chỉnh | Tuần 2 mục 1.5 | Đức |
| Câu chữ báo cáo về token, đường dẫn `map.js`, mẫu PDF | Tuần 2 mục 1.1, tuần 3 mục 1, tuần 5 mục 2 | Đăng |
| Ô trống của yêu cầu gửi WeMap: giảng viên, tên miền, ngày bảo vệ | Tuần 3 mục 3 | Đăng |
| Bổ sung thủ công trường, văn phòng, điểm xe buýt | Tuần 3 mục 6 | Đăng |
| Giới hạn lượt gọi WeMap | Tuần 4 mục 12 | Tú |
| Giới hạn số dự án theo gói Pro | Tuần 5 mục 2 | Ánh (cả nhóm chốt số) |
| Ảnh chụp 7: gói, dự án, PDF | Tuần 5 mục 2 | Đức |
| Ngân sách trong câu chuyện demo | Tuần 5 mục 5 | Cả nhóm |
| Kiểm tra tài liệu tham khảo [12]–[18], bỏ Turf.js | Tuần 5 mục 10 | Đăng |

## Phụ thuộc và mốc bàn giao

| Mốc | Ai giao | Ai nhận | Hạn |
| --- | --- | --- | --- |
| Migration 0002 đã merge | Tùng | Ánh, Tú | Ngày 1, 12:00 |
| Dữ liệu OSM Cầu Giấy nạp lại | Tùng | Đăng (thực địa), Đức | Ngày 1, 12:00 |
| Ranh giới 34 tỉnh | Tùng | Đức | Ngày 1, 21:00 |
| Lưới 250 m | Tùng | Ánh, Tú | Ngày 1, 21:00 |
| Danh sách `geo_code` 34 tỉnh | Tùng | Đăng | Ngày 1, 15:00 |
| Dân số 34 tỉnh đã nạp | Đăng | Đức | Ngày 1, 21:00 |
| CSV cửa hàng chuỗi | Đăng | Ánh | Ngày 2, 12:00 |
| Chỉ số Q/A/C theo ô | Tùng | Ánh | Ngày 2, 12:00 |
| Phiếu khảo sát (đợt chốt) | Tú | Tú (pipeline), Ánh (D) | Ngày 2, 12:00 |
| API lưới + `locations/analyze` | Ánh, Tùng | Đức | Ngày 2, 17:00 |
| API khoảng cách | Tùng | Tú | Ngày 2, 15:00 |
| API tài khoản | Ánh | Đức | Ngày 2, 21:00 |
| Link triển khai | Tùng | Đăng | Ngày 3, 10:00 |
| Đóng băng tính năng | Cả nhóm | Đăng (video, nghiệm thu) | Ngày 3, 12:00 |
| Nộp báo cáo tuần 5 | Đăng | Giảng viên | Ngày 3, cuối ngày |

## Cắt giảm nếu trễ

Áp dụng theo thứ tự từ trên xuống, sau buổi họp 08:30 ngày 2:

1. VNPay sandbox: không làm.
2. Gom cụm điểm: bỏ, giữ lớp điểm lẻ.
3. Phân tích độ nhạy: chỉ ghi phương pháp, chưa có số.
4. Reverse geocoding: ghi hạn chế, chỉ dùng WeGeocoder tìm xuôi.
5. Công cụ đo khoảng cách và luồng 4 bước dạng thanh bước (phần của Tú): thay bằng đoạn mô tả luồng trong báo cáo, dùng khoảng cách tới quán gần nhất trong hồ sơ vị trí.
6. Lưu dự án: chỉ lưu và mở lại trọng số cùng Marker, bỏ danh sách so sánh.
7. Ranh giới 34 tỉnh: dùng bản tạm gắn nhãn "dữ liệu minh họa".

Mỗi mục đã cắt phải được ghi vào phần "Hạn chế" của báo cáo, kèm lý do.

## Theo dõi tiến độ

Cuối mỗi ngày, mỗi người tự ghi một dòng vào bảng dưới: đã xong gì, PR nào, đang vướng gì.

| Ngày | Người | Đã xong (PR) | Vướng |
| --- | --- | --- | --- |
| 14/12 | Tùng | | |
| 14/12 | Ánh | | |
| 14/12 | Đức | | |
| 14/12 | Tú | | |
| 14/12 | Đăng | | |
| 15/12 | Tùng | | |
| 15/12 | Ánh | | |
| 15/12 | Đức | | |
| 15/12 | Tú | | |
| 15/12 | Đăng | | |
| 16/12 | Tùng | | |
| 16/12 | Ánh | | |
| 16/12 | Đức | | |
| 16/12 | Tú | | |
| 16/12 | Đăng | | |
