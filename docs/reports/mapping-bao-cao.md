# Đối chiếu nội dung báo cáo với mã nguồn

Trạng thái bên dưới đã rà lại toàn bộ ngày 28/12/2026 với mã nguồn, dữ liệu trên [trang thật](https://vietmarketmap.vercel.app) và GitHub. Kết quả phân tích xem [research-hanoi.md](../research-hanoi.md) và [customer-study.md](../customer-study.md).

Theo dõi từng mục trong file nội dung báo cáo tuần 1–5 (bản nháp riêng của nhóm, không có trên GitHub) đã làm hay chưa. Mỗi khi xong một việc, cập nhật cột **Trạng thái** và **Mã nguồn** trong cùng pull request. Chỉ ghi vào báo cáo những gì đã có bằng chứng ở cột cuối.

**Cập nhật lần cuối:** 30/12/2026, trang công khai ghi rõ danh bạ công ty chỉ dùng nội bộ, nơi nguồn mở chưa ghi quán nào hiện "chưa có dữ liệu" thay cho 0, tab Chọn giải thích vì sao khác tab Xếp hạng; trang bản đồ giữ lựa chọn khi sang Phân tích rồi quay về; dựng báo cáo bài tập lớn (Word, PDF, 36 hình) ở `docs/reports/bao-cao-cuoi-ky/`; bổ sung bảng nguồn dữ liệu, bỏ phần điểm đánh giá quán khỏi giao diện, sửa ngày chụp dữ liệu điểm; thêm tải PDF từ dự án đã lưu có nền WeMap, đường dẫn lên, xuống cấp hành chính và phần đóng góp điểm của ô lưới; rà lại toàn bộ các dòng theo mã đang chạy (trước đó nhiều dòng còn theo lần rà 13/12). Lịch sử thay đổi xem `git log`.

Đường dẫn mã nguồn: nghiệp vụ, SQL, migration, pipeline nằm trong `backend/`; trang Jinja2, HTMX và `map.js` nằm trong `frontend/app/`.

| Ký hiệu | Nghĩa |
| --- | --- |
| ✅ | Đã làm, có trong mã nguồn |
| 🟡 | Làm một phần (ghi rõ còn thiếu gì) |
| ❌ | Chưa làm |
| 📝 | Việc của nhóm ngoài mã nguồn (tài liệu, liên hệ, thực địa): nhóm tự đánh dấu |
| ⛔ | Ngoài phạm vi đồ án: chỉ ghi vào "Hạn chế" / "Hướng phát triển" |

Lưu ý chung: giao diện đã thiết kế lại từ ngày 25/12/2026 và đã thử với token WeMap thật trên Chrome, nên ảnh chụp cũ trong báo cáo cần chụp lại. Dữ liệu điểm chỉ có ở Hà Nội; các tỉnh khác chỉ có dân số.

## Báo cáo tuần 1 (18/11/2026)

| Mục | Nội dung | Trạng thái | Mã nguồn / tài liệu | Bằng chứng cần chụp |
| --- | --- | --- | --- | --- |
| 1 | Khái niệm, người dùng mục tiêu, bảng đầu vào – xử lý – đầu ra | 📝 | báo cáo | — |
| 2.1 | Ba mức thu phóng: toàn quốc → cấp tỉnh → địa phương | ✅ đổi bằng ô chọn Cấp địa giới: Việt Nam, 34 tỉnh, 126 xã/phường; chỉ Hà Nội có cấp xã/phường | `map.js` (`#area-level`), `pipelines/admin.py` | Ba ảnh: 34 tỉnh, Hà Nội, một phường được chọn |
| 2.1 | Lưu mã hành chính, ngày hiệu lực, mã cha | ✅ mã chính thức, mã cha, hiệu lực 01/07/2025, phiên bản VN-2025 | `0001_initial.py`, `pipelines/admin.py` | Ảnh bảng `admin_units` (psql) |
| 2.1 | Bảng đối chiếu địa bàn cũ–mới | ⛔ | — | — |
| 2.2 | Phóng to, thu nhỏ, chọn địa bàn, xem chi tiết | ✅ | `map.js` (`selectArea`), `partials/area_profile.html` | Ảnh hồ sơ sau khi click |
| 2.2 | Quay về cấp hành chính cao hơn | ✅ đường dẫn Việt Nam › Hà Nội ở đầu hồ sơ, bản đồ đổi cấp theo | `partials/area_profile.html`, `map.js` (`showLevel`), `repositories/regions.py` (`parents`) | Ảnh hồ sơ Cầu Giấy có đường dẫn cấp |
| 2.2 | Bật/tắt lớp, độ đậm lớp màu, chú giải có đơn vị và nguồn | ✅ chú giải ghi năm dân số, ngày chụp điểm OSM; dòng nguồn WeMap, OpenStreetMap hiện cả trên điện thoại | `map.html` cột trái (nhóm gập được), `renderLegend` trong `map.js` | Ảnh cột trái + chú giải |
| 2.2 | Vẽ vùng khảo sát; đếm điểm, dân số ước tính trong vùng | ✅ | `POST /api/v1/survey/count`, `/ui/survey-count`, `backend/app/services/survey.py` | Ảnh vùng vẽ + kết quả đếm |
| 2.2 | Khoảng cách đường thẳng | ✅ giữa hai điểm A, B, cả hai chế độ bản đồ | `renderDistance` trong `map.js` | Ảnh tab Vị trí có A, B |
| 2.2 | Vùng 5–10–15 phút di chuyển | ✅ đi bộ, xe máy trên mạng đường OSM (WeMap không có dịch vụ này) | `POST /api/v1/market/isochrones`, `/ui/isochrones`, `partials/isochrones.html` | Ảnh tab Vị trí + ba vùng màu |
| 2 | **Nghiệm thu:** từ bản đồ Việt Nam tới xã/phường, click đúng hồ sơ theo mã; bản đồ và biểu đồ đồng bộ | ✅ đi lên và xuống cấp ngay trong hồ sơ; chỉ Hà Nội có cấp xã/phường | `map.js`, `partials/area_profile.html`, test `test_move_between_admin_levels` | Ảnh Việt Nam, Hà Nội, Cầu Giấy |
| 3.1 | Bản ghi chỉ tiêu: `indicator_id, geo_code, geography_version, period, value, unit, source_id, observation_status, quality_flag` | ✅ | bảng `indicator_values` trong `0001_initial.py` | Ảnh `\d indicator_values` (psql) |
| 3.2 | Lớp hành chính | ✅ 34 tỉnh và 126 xã/phường Hà Nội, ranh giới đã đơn giản hóa | `pipelines/admin.py` | Số địa bàn: 34 và 126 |
| 3.2 | Lớp dân số | ✅ 126 xã/phường theo đề án 2025, 34 tỉnh theo Cục Thống kê; đều là số tham chiếu. WorldPop không còn dùng | `pipelines/admin.py`, `pipelines/province_population.py` | 126 và 34 dòng |
| 3.2 | Lớp khách hàng (khảo sát) | ⛔ không còn trong kế hoạch, dùng nguồn thứ cấp | — | — |
| 3.2 | Lớp điểm bán và đối thủ | 🟡 1.561 quán OSM, bản đồ gộp thêm nguồn mở khác; đối chiếu trực tuyến, chưa xác minh thực địa | `pipelines/hanoi_import.py`, `pipelines/market_expansion.py` | Số điểm theo loại |
| 3.3 | 14 lớp bổ sung (sức mua, dòng người, mặt bằng…) | ⛔ | — | — |
| 3.4 | Phân biệt nhu cầu – mong muốn – hành vi | 🟡 📝 hồ sơ Cầu Giấy hiện nhu cầu, mong muốn của ba nhóm khách (giả định, nguồn thứ cấp); nhóm viết phần hành vi | `area_profile.html`, `customer_personas.py`, `customer_balance.py`; báo cáo | Ảnh hồ sơ Cầu Giấy |
| 4.1 | Bố cục ba cột: lọc – bản đồ – hồ sơ; dưới 1100px bộ lọc thành tab "Lớp" | ✅ | `frontend/app/templates/map.html`, `static/css/app.css` | Ảnh toàn màn hình |
| 4.1 | Tô màu theo số tuyệt đối hoặc tỷ lệ, không chung thang màu | ✅ | `INDICATORS` trong `frontend/app/ui.py`, `fillExpression` trong `map.js` | Ảnh hai cách tô |
| 4.1 | Khoảng trống quán cà phê theo phường so với mức chung Hà Nội | ✅ 71 phường có số; 55 phường OSM chưa ghi quán nào để màu xám. Chỉ là so sánh, không phải nhu cầu thật | `services/regions.py` (`cafe_gaps`), `services/market_gaps.py`, `ui.py` | Ảnh lớp màu + chú giải |
| 4.1 | So sánh 2–8 mặt bằng chọn trên bản đồ WeMap (Studio) | ✅ đặt, kéo điểm và vòng bán kính trên nền WeMap; số liệu từ dữ liệu nội bộ | `studio.js` (`openSiteMap`), `studio.html`, `services/studio.py` | Ảnh tab Mặt bằng có bản đồ và bảng so sánh |
| 4.1 | Biểu đồ/bảng so sánh 2–5 khu vực | ✅ dạng bảng | `partials/ranking.html` | Ảnh bảng so sánh |
| 4.1 | Bộ lọc ngành hàng, nhóm khách, năm, nguồn | ✅ nhóm khách ở tab Chọn; ngành, nguồn, năm ở Thị trường mở rộng. Dân số (2025) và điểm OSM chỉ có một thời điểm nên ghi rõ thay vì lọc | `start.html`, `market_filters.html`, `repositories/market_sources.py`, `expansion.js` | Ảnh tab Chọn, ảnh lọc theo nguồn và năm |
| 4.1 | Ghi "chưa có dữ liệu", "ước tính", "cấp tỉnh" tại chỉ số | ✅ "chưa có dữ liệu", "ước tính", "Tham chiếu"; danh sách nguồn ghi cấp của từng nguồn. Hồ sơ phường không dùng chỉ tiêu cấp tỉnh nên không cần nhãn "cấp tỉnh" | `partials/area_profile.html`, `services/regions.py` (`data_notes`) | Ảnh hồ sơ Cầu Giấy và hồ sơ một tỉnh ngoài Hà Nội |
| 4.2 | Tìm địa danh: tên mới, mã địa bàn, có/không dấu | ✅ | `GET /api/v1/search/places`, `/ui/search` | Ảnh gõ "ha dong" ra "Hà Đông" |
| 4.2 | Tìm theo tên cũ | ⛔ cần bảng đối chiếu cũ–mới | — | — |
| 4.2 | Tìm theo tiêu chí | ✅ lọc ô lưới Cầu Giấy (tuần 4) | `api/v1/endpoints/coffee.py`, `map.html` | Ảnh trước và sau khi lọc |
| 4.2 | Tìm theo vùng phục vụ | ✅ vẽ đa giác; vùng 5/10/15 phút; vòng 400/800 m quanh cửa hàng A | `survey/count`, `market/isochrones`, `locations/analyze` | Ảnh tab Vị trí |
| 4.3 | Điểm cơ hội, giải thích, đổi trọng số, độ tin cậy, nhãn "khảo sát tiếp" | ✅ theo xã/phường, chuẩn hóa min-max; tách nơi điểm dưới mốc 60 với nơi chưa đủ dữ liệu, mỗi nơi có lý do; ẩn trọng số nhu cầu khi không có số liệu. Lưới 250 m có điểm riêng (tuần 4) | `backend/app/services/scoring.py`, `ranking.py`, `partials/ranking.html`, `rank_row.html` | Ảnh tab Xếp hạng (đủ ba nhóm) + "Vì sao?" + sau khi đổi trọng số |
| 4.3 | Luồng 4 bước Chọn – Khám phá – So sánh – Xác minh | ✅ tab Chọn (ngành cố định là cà phê mang đi, nhóm khách, ngân sách một ly) dẫn sang Hồ sơ, Xếp hạng, Vị trí; nhu cầu của nhóm khách là giả định | `services/start.py`, `services/site_checks.py`, `start.html`, `flow.html`, `site_checks.html`, `map.js` | Ảnh tab Chọn, bảng so sánh 5 phường, danh sách Xác minh có kết quả đã ghi |
| 4 | **Nghiệm thu:** tìm khu vực, giải thích, đổi trọng số thấy cập nhật, dữ liệu thiếu hiện rõ | ✅ | như trên; test `frontend/tests/e2e/test_browser.py` | Ảnh như trên |
| 5–6 | Kế hoạch 5 tuần, phân công | 📝 | báo cáo | — |
| 7 | Tài liệu tham khảo [1]–[11] | 📝 còn đường dẫn trong ngoặc vuông | báo cáo | — |

## Báo cáo tuần 2 (25/11/2026)

| Mục | Nội dung | Trạng thái | Mã nguồn / tài liệu | Bằng chứng cần chụp |
| --- | --- | --- | --- | --- |
| 1.1 | Nạp SDK qua CDN, token từ biến môi trường chèn vào `window.APP_CONFIG` | ✅ | `frontend/app/templates/base.html`, `map.html`, `frontend/app/config.py` | Ảnh bản đồ chạy với token (che token) |
| 1.1 | Khởi tạo map (`accessToken`, `container`, `center`, `zoom`) | ✅ | `map.js` hàm `initMap` | Ảnh bản đồ |
| 1.2 | Source + Layer sau `style.load`; circle/fill/line; `interpolate` theo zoom | ✅ | `map.js` hàm `ensureLayers` | Ảnh lớp ranh giới + điểm |
| 1.2 | Marker và Popup | ✅ Popup khi rê chuột; Marker đánh số, Marker A/B kéo thả | `map.js` | Ảnh popup tên phường, ảnh Marker A/B |
| 1.3 | Tương tác click, `flyTo` | ✅ dùng `map.on("click", layerId, …)` thay cho `addInteraction` | `map.js` | — |
| 1.3 | WeGeocoder, WeStyleSelector | ✅ | `map.js` hàm `initMap` | Ảnh ô tìm địa chỉ + nút đổi style |
| 1.3 | WeRouting | ✅ dùng `weRoutingProvider` của SDK (Route API v2) với bảng chỉ dẫn riêng, không dùng control `WeRouting`; chỉ có tuyến ô tô | `map.js` hàm `wemapRoute` | Ảnh tuyến WeMap + chỉ dẫn từng chặng |
| 1.5 | Thêm lại layer sau khi đổi style | ✅ | `style.load` → `ensureLayers` | Đổi style rồi chụp lớp vẫn còn |
| 1.5 | Gom cụm điểm | ✅ (tuần 4 mục 7) | `map.js` (`updatePois`), `company-layers.js` (`mapClusters`), `local-map.js` (`regroup`), test `test_points_cluster_on_the_local_map` | Bản đồ lúc mở trang có cụm quán cà phê |
| 2.1–2.2 | Đánh giá nguồn theo 7 tiêu chí, nguồn mức 1/2 | ✅ đủ 7 tiêu chí cho nguồn chính; có hai gói thị trường, danh bạ công ty, nguồn về khách hàng và rủi ro giấy phép | `docs/data-sources.md`, bảng `sources` | Bảng có số liệu thật |
| 2.3 | Tách trạng thái quan sát / ước tính / khảo sát | ✅ dữ liệu đang dùng là quan sát và tham chiếu; không có chỉ tiêu khảo sát | cột `observation_status`, nhãn trong hồ sơ | Ảnh hồ sơ có nhãn |
| 3 | Công nghệ: WeMap GL JS, FastAPI, Jinja2 + HTMX, PostGIS, Docker Compose, không Redis | ✅ | `pyproject.toml`, `docker-compose.yml` | Ảnh `docker compose ps` + `localhost:8000/docs` |
| 5 | Phân công tuần 2 | 📝 | báo cáo | — |

## Báo cáo tuần 3 (02/12/2026)

| Mục | Nội dung | Trạng thái | Mã nguồn / tài liệu | Bằng chứng cần chụp |
| --- | --- | --- | --- | --- |
| 1 | Điều chỉnh: bỏ Redis, thống nhất Python, vùng tiếp cận không mặc định dùng WeRouting | ✅ | toàn repo | — |
| 2 | Chốt phạm vi: đồ uống mang đi, phường Cầu Giấy, lưới 250 m, 34 tỉnh | ✅ dữ liệu phủ 126 xã/phường Hà Nội, thí điểm sâu ở Cầu Giấy (`00166`) với lưới 250 m; toàn quốc chỉ cấp tỉnh | `pipelines/admin.py`, `pipelines/cau_giay_grid.py` | Ảnh lưới Cầu Giấy |
| 3 | Xin API key WeMap; quản lý key qua `.env` | 🟡 📝 quản lý key ✅ (`.env.example`, `.gitignore`); việc xin key nhóm tự ghi | `.env.example` | Ảnh/email phản hồi của WeMap (che key) |
| 4 | Cấu trúc thư mục theo báo cáo | ✅ `backend/` + `frontend/`; cây trong báo cáo đã sửa ngày 13/12, cần xem lại phần ghi "(tuần 4)", "(tuần 5)" theo cây hiện tại | toàn repo, `README.md`, `docs/architecture.md` | Ảnh cây thư mục |
| 4 | Chạy toàn bộ bằng `docker compose up` | ✅ db + backend + frontend | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` | Ảnh `docker compose up` + trang chạy |
| 4 | Schema đổi qua migration | ✅ | `backend/alembic/versions/` | Ảnh `alembic history` |
| 4 | CI: ruff, mypy, pytest, Playwright | ✅ hai job `backend`, `frontend` chạy trên GitHub cho mỗi PR và mỗi lần merge; PR #24 xanh | `.github/workflows/ci.yml` | Ảnh tab Actions |
| 4 | Bảo vệ nhánh `main`, PR có người duyệt | ❌ 📝 GitHub báo `main` chưa được bảo vệ (rà 28/12/2026); chủ repo bật | — | Ảnh cài đặt branch protection |
| 4 | Pre-commit, `uv.lock`, test unit/integration/e2e | ✅ | `.pre-commit-config.yaml`, `backend/uv.lock`, `frontend/uv.lock`, `backend/tests/`, `frontend/tests/` | Ảnh kết quả `pytest` |
| 4 | Kết quả: [x]/5 thành viên chạy được; số commit, PR | 📝 | — | — |
| 5 | Lược đồ 6 bảng: `admin_unit, indicator_value, poi, grid_cell, survey_response, source` | 🟡 có `admin_units`, `indicator_values`, `pois`, `sources`; lưới lưu trong tệp dữ liệu, không có bảng `grid_cell`; bỏ `survey_response` vì không khảo sát; `pois` thiếu `price_range, open_hours, verify_status, brand` | `backend/alembic/versions/` | Ảnh `\dt` |
| 5 | API `GET /regions?level=&parent=` | ✅ | `backend/app/api/v1/endpoints/regions.py` | Ảnh Swagger |
| 5 | API `GET /regions/{geo_code}/profile` kèm năm, đơn vị, nguồn | ✅ | như trên | Ảnh Swagger |
| 5 | API `GET /pois?bbox=&category=` | ✅ | `backend/app/api/v1/endpoints/pois.py` | Ảnh Swagger |
| 5 | Fill layer 34 tỉnh tô theo dân số; click → hồ sơ + `flyTo` | ✅ chọn cấp "Tỉnh, thành phố", chỉ số Dân số | `pipelines/province_population.py`, `map.js` | Ảnh chụp 1 |
| 5 | Circle layer quán/trường/văn phòng/xe buýt theo `category` | ✅ | `map.js` lớp `pois-circle` | Ảnh chụp 2 |
| 5 | WeGeocoder | ✅ | `map.js` | — |
| 6 | Ranh giới 34 tỉnh | ✅ | `pipelines.admin` | Ảnh bản đồ cả nước |
| 6 | Ranh giới phường Cầu Giấy | ✅ mã `00166`, Vietnamese Provinces Database 5.2.0, giấy phép MIT; ranh giới đã đơn giản hóa | `pipelines/admin.py` | Ảnh phường Cầu Giấy |
| 6 | Dân số cấp tỉnh (Cục Thống kê) | ✅ 34 tỉnh và cả nước, kỳ 2025, nhãn tham chiếu | `pipelines/province_population.py` | 35 dòng nạp được |
| 6 | Dân số lưới WorldPop, nhãn "ước tính" | ⛔ không còn dùng cho bản Hà Nội; thay bằng số tham chiếu trong đề án 2025. Luồng nạp cũ còn trong mã | `pipelines.run worldpop` | — |
| 6 | Quán đồ uống OSM + xác minh thực địa | 🟡 đối chiếu trực tuyến xong; không đi thực địa nên báo cáo không ghi là "đã xác minh" | `pipelines/cafe_evidence.py`, [doi-chieu-truc-tuyen.md](../doi-chieu-truc-tuyen.md), `pipelines/field_check.py`, cột `verified`, [thuc-dia.md](../thuc-dia.md) | [x]/[y] quán đã xác minh |
| 6 | Trường, văn phòng, điểm xe buýt | ✅ toàn Hà Nội: 1.756 điểm giáo dục, 1.390 văn phòng, 4.994 điểm giao thông | `pipelines/hanoi_import.py` | Số điểm theo loại |
| 7 | Kiểm tra WeRouting có vùng thời gian không; bán kính 400/800 m | ✅ thử 25/12/2026: provider của SDK chỉ có `getRoute`, không có vùng thời gian; Route API v2 với `profile=foot`, `motorcycle` trả 400 "Available profiles: [car]". Vòng 400/800 m đã vẽ trên bản đồ | `locations/analyze`, `map.js` (`site-rings`) | Ảnh vòng 400/800 m; kết quả thử ở cột bên |
| 8 | Bảng hỏi 11 câu, phát phiếu, ≥ 100 phiếu | ⛔ không còn trong kế hoạch, dùng nguồn thứ cấp | `docs/customer-survey.md`, `docs/research-hanoi.md` | — |
| 9–11 | Phân công, vướng mắc, kế hoạch tuần 4 | 📝 | báo cáo | — |

## Báo cáo tuần 4 (09/12/2026)

| Mục | Nội dung | Trạng thái | Mã nguồn / tài liệu | Bằng chứng cần chụp |
| --- | --- | --- | --- | --- |
| 2 | Lưới 250 m, ba chỉ số Q, A, C cho từng ô | 🟡 82 ô Cầu Giấy, 72 ô có điểm; có điểm hút khách và cạnh tranh, không có dân số theo ô | `pipelines/cau_giay_grid.py`, `coffee_grid.py`, `coffee_score.py` | Ảnh lớp lưới + thẻ một ô |
| 2 | Chuẩn hóa percentile rank; `S = 0,40Q + 0,33A − 0,27C`; phần đóng góp từng chỉ số | 🟡 công thức này áp dụng cho xã/phường, min-max; ô lưới dùng công thức 60/40 riêng, thẻ ô đã tách điểm từng phần. Sửa báo cáo theo mục 8 cuối trang | `backend/app/services/scoring.py`, `backend/pipelines/coffee_score.py` | — |
| 2 | Điểm tin cậy 3 tiêu chí (kế hoạch mới, bỏ số phiếu); nhãn "Cần khảo sát thêm" cho top 20% tin cậy thấp | 🟡 dạng khác: xã/phường 70% độ đủ dữ liệu, 30% tỷ lệ xác minh; ô lưới có nhãn "Ít tín hiệu", "Thiếu điểm hút khách" | `scoring.py`, `coffee_confidence.py` | — |
| 2 | Phân tích độ nhạy ±10 điểm % | ✅ theo xã/phường, đổi từng trọng số ±20% (7 kịch bản), không phải ±10 điểm %; 4/5 nơi luôn ở nhóm 5 đầu | `services/weight_stability.py`, `ranking.html` | Ảnh mục Độ ổn định ở tab Xếp hạng |
| 3 | Tìm địa danh (WeGeocoder + `unaccent`) | ✅ | `search/places`, `map.js` | — |
| 3 | Tìm theo tiêu chí (lọc ô) | ✅ `GET /api/v1/coffee/grid?max_cafes=&school_m=`, không có `/search` riêng | `api/v1/endpoints/coffee.py`, `map.js` | Ảnh trước và sau khi lọc |
| 3 | Tìm theo vùng phục vụ (điểm + bán kính hoặc đa giác) | ✅ đa giác, vòng 400/800 m, vùng 5/10/15 phút | `survey/count`, `locations/analyze`, `market/isochrones` | — |
| 4 | Ba cột, lưới tô theo S, chú giải ghi công thức | ✅ theo công thức trong mã (60% hút khách, 40% ít cạnh tranh); đã thử trên nền WeMap trực tuyến 27/12, chưa chụp ảnh | `map.html`, `map.js`, `local-map.js` | Ảnh chụp 3 |
| 4 | Ô tin cậy thấp viền nét đứt | ✅ trên bản đồ và trong Studio | `map.js`, `local-map.js`, `cells.js` | Ảnh phóng gần ranh phường |
| 4 | So sánh tối đa 5, cập nhật khi kéo trọng số | ✅ theo phường | `partials/ranking.html` | Ảnh chụp 4 |
| 4 | WeStyleSelector, thêm lại layer | ✅ | `map.js` | — |
| 5 | Marker kéo thả, `POST /api/v1/locations/analyze`, vòng 400/800 m, Popup `setDOMContent` | ✅ kéo A thì vòng 400/800 m và số đếm cập nhật; số liệu hiện ở tab Vị trí thay cho Popup | `map.js`, `research-map.js`, `partials/site_panel.html` | Ảnh chụp 5 |
| 5 | Reverse geocoding địa chỉ | ✅ địa chỉ gần điểm A, B qua `weGeoCoderProvider(...).reverse`; thử với WeMap thật 27/12 | `map.js` (`showAddress`) | Ảnh tab Vị trí có địa chỉ và khoảng cách A–B |
| 6 | WeRouting chỉ đường đi bộ từ điểm hút khách | 🟡 đi bộ, xe máy chạy trên mạng OSM vì khóa WeMap chỉ có tuyến ô tô; thẻ ô lưới liệt kê 3 điểm hút khách gần nhất, bấm là vẽ tuyến | `/ui/route`, `partials/route.html`, `map.js` (`cellCard`) | Ảnh chụp 6 |
| 7 | Gom cụm điểm, click cụm để phóng to | ✅ | `map.js` (`updatePois`), `company-layers.js` (`mapClusters`), `local-map.js` (`regroup`), test `test_points_cluster_on_the_local_map` | Trước và sau khi bấm một cụm |
| 8 | Kiểm chứng bằng cửa hàng chuỗi (top 20%) | ✅ lưới Cầu Giấy: 1/10 điểm trên 23,3% diện tích, mẫu quá nhỏ; toàn Hà Nội: 145/251 (57,8%), thua mật độ dân số (177/251) do điểm trừ cạnh tranh | `coffee_holdout.py`, `customer_validation.py`, `chain_benchmark.py`, [customer-study.md](../customer-study.md) | Ảnh Studio, tab Nhu cầu và giá, mục "Vì sao mô hình thua" |
| 9 | Kết quả khảo sát sơ bộ | ⛔ thay bằng bảng nhu cầu – mong muốn từ nguồn thứ cấp (đã làm) | [customer-study.md](../customer-study.md), `docs/viec-can-lam.md` mục 4 | Bảng có nguồn |
| 10 | Kiểm thử 10 ca | 🟡 tự động: đồng bộ hồ sơ, trọng số cạnh tranh = 0, đếm trong vùng, đếm 400 m, cụm, nhãn thiếu dữ liệu; thử tay: đổi nền WeMap, tuyến ô tô; đã đo thời gian phản hồi. | `backend/tests/`, `frontend/tests/` | Bảng Đạt/Chưa; thời gian trung vị: hồ sơ 0,48 giây, tìm kiếm 0,62 giây, phân tích vị trí 1,04 giây |
| 11–12 | Phân công, vướng mắc, kế hoạch tuần 5 | 📝 | báo cáo | — |

## Báo cáo tuần 5 – Tổng kết (16/12/2026)

| Mục | Nội dung | Trạng thái | Mã nguồn / tài liệu | Bằng chứng cần chụp |
| --- | --- | --- | --- | --- |
| 1 | Tiến trình 5 tuần | 📝 | báo cáo | — |
| 2 | Mô hình kinh doanh, 3 gói dịch vụ | ✅ có Canvas, trang giá, so sánh cách làm thay thế, chi phí, hòa vốn, phễu; nhóm đã chốt Pro 149.000đ/tháng | `docs/business-model.md`, `backend/app/services/plans.py`, `/pricing` | Ảnh trang giá |
| 2 | Đăng ký, đăng nhập (argon2; phiên trong database thay JWT) | ✅ | `backend/app/services/accounts.py`, `frontend/app/account.py`, migration 0013 | Ảnh trang đăng ký, tài khoản |
| 2 | Bảng `user`, `subscription`, `project`, `payment` | ✅ `users`, `subscriptions`, `projects`, `payments` | migration 0013–0015 | — |
| 2 | Lưu và mở lại dự án đúng trạng thái | ✅ | `backend/app/services/projects.py`, `frontend/app/projects.py`, `backend/tests/integration/test_projects.py` | Ảnh trang Dự án, dự án mở lại trên bản đồ |
| 2 | Quyền theo gói kiểm tra ở backend (403) | ✅ | `backend/app/services/plans.py`, `backend/tests/integration/test_accounts.py` | Ảnh lời mời nâng cấp + phản hồi 403 |
| 3 | Tiêu đề bảo mật: CSP, chống nhúng khung | ✅ | `frontend/app/security.py`; test `test_security_headers_on_every_response` | Ảnh tab Network |
| 2 | Điều khoản, chính sách bảo mật, thanh toán và hoàn tiền; đồng ý khi đăng ký; tự xóa tài khoản | ✅ nội dung chờ nhóm duyệt | `frontend/app/policies.py`, `frontend/app/templates/policies/`, `frontend/app/payment.py` (`/checkout`), migration 0016, `docs/legal.md` | Ảnh ba trang chính sách, trang đăng ký, trang xác nhận đơn |
| 2 | Xuất PDF, Excel | ✅ dựng bằng ReportLab: báo cáo Studio, lưới Cầu Giấy và từng dự án đã lưu (nền chụp bằng WeMap SDK, dự phòng vẽ từ dữ liệu OSM), có ghi nguồn | `backend/app/services/studio_reports.py`, `backend/app/services/coffee_pdf.py`, `backend/app/services/project_report.py`, `frontend/app/templates/project_report.html` | Ảnh chụp 7: trang PDF có lưới |
| 2 | Thanh toán VNPay sandbox (tùy chọn) | ✅ trên trang thật ngày 27/12/2026: trả thử thành công, hủy đơn, nhận IPN từ VNPay | `backend/app/services/vnpay.py`, `backend/app/services/payments.py`, `frontend/app/payment.py`, `backend/tests/integration/test_payments.py` | Ảnh trang VNPay, trang thanh toán thành công |
| 3 | Bản demo trực tuyến có HTTPS | ✅ Vercel, Neon, Vercel Blob | <https://vietmarketmap.vercel.app>, `docs/deploy-vercel.md` | Ảnh trang trên máy tính và điện thoại |
| 3 | Mã nguồn, CI, README cài đặt từ đầu | ✅ CI chạy trên GitHub cho mỗi PR | `README.md`, `.github/workflows/ci.yml` | Ảnh CI xanh |
| 3 | Hướng dẫn sử dụng | 🟡 có phần chữ, thiếu ảnh từng bước | `docs/user-guide.md` | Ảnh từng bước |
| 3 | Video demo, slide | ❌ 📝 | — | — |
| 4 | Nghiệm thu 11 tiêu chí | ❌ 📝 nhóm lập bảng | — | Bảng Đạt/Chưa |
| 5 | Kịch bản demo | 🟡 đã viết 10 bước theo trang thật, chưa tập và chưa quay | `docs/kich-ban-demo.md` | Ảnh từng bước |
| 6 | Kết quả phân tích thí điểm (top 3 ô) | ✅ có số: `00166-2326-9307` (83,7), `00166-2326-9306` (80,6), `00166-2325-9307` (76,0). Kiểm chứng chưa đạt nên chỉ để tham khảo; đã đưa vào báo cáo cuối kỳ | `GET /api/v1/coffee/grid`, [customer-study.md](../customer-study.md) | Ảnh thẻ ba ô |
| 7–8 | Hạn chế, hướng phát triển | ✅ phần Kết luận | `docs/reports/bao-cao-cuoi-ky/` | — |
| 9–10 | Đóng góp thành viên, tài liệu tham khảo | ✅ 21 tài liệu tham khảo, bảng phân công và tỷ lệ đóng góp | `docs/reports/bao-cao-cuoi-ky/` | — |

## Chỗ báo cáo cần sửa cho khớp với mã đã làm

1. **addInteraction (tuần 2 mục 1.3):** mã dùng `map.on("click", "areas-fill", handler)`, API kiểu Mapbox GL mà WeMap GL JS 0.0.4 kế thừa. Sửa câu trong báo cáo cho khớp.
2. **Đếm trong vùng khảo sát (tuần 2 mục 1.4):** mã làm bằng PostGIS, không dùng Turf.js. Bỏ Turf.js khỏi báo cáo, và bỏ tài liệu tham khảo [17] nếu không dùng.
3. **Tên bảng (tuần 3 mục 5):** báo cáo ghi số ít (`admin_unit`, `poi`…), mã đang dùng số nhiều (`admin_units`, `pois`…). Đổi bằng migration ở tuần 3 hoặc sửa báo cáo theo mã.
4. **Tài liệu tham khảo [1]–[11]:** điền đường dẫn còn trong ngoặc vuông.
5. **Số liệu 34 tỉnh, 3.321 xã:** đối chiếu lại với nguồn chính thức trước khi giữ.
6. ~~**Cây thư mục (tuần 3 mục 4)**~~ — đã sửa ngày 13/12/2026. Trước đó báo cáo ghi một project Python ở gốc (`app/`, `pipelines/`, `alembic/`, `tests/`). Mã đã chia hai ứng dụng: `backend/` (FastAPI JSON API, PostGIS, Alembic, pipelines, tests) và `frontend/` (FastAPI + Jinja2 + HTMX + `map.js`, gọi backend qua HTTP), mỗi bên `pyproject.toml`, `uv.lock`, `Dockerfile`, `tests/` riêng; Docker Compose chạy `db`, `backend`, `frontend`. Thay cây trong báo cáo bằng cây ở `README.md` mục "Cấu trúc thư mục".
7. **Khảo sát (tuần 1–4):** bỏ bảng hỏi, mục tiêu 100 phiếu, kết quả khảo sát và chỉ số D. Thay bằng bảng nhu cầu – mong muốn từ nguồn thứ cấp; điểm tin cậy còn 3 tiêu chí.
8. **Công thức điểm (tuần 4 mục 2):** ghi hai công thức riêng. Xã/phường: `0,40Q + 0,33A + 0,27(1 − C)`, chuẩn hóa min-max. Ô lưới 250 m: 60% điểm hút khách trong 400 m + 40% ít cạnh tranh, chia cho giá trị lớn nhất. Bỏ "percentile rank". Lý do lưới không có dân số: chỉ có dân số cả phường, chia xuống ô sẽ tạo ra số không có căn cứ.
9. **Vùng phục vụ (tuần 2 mục 1.4, tuần 3 mục 7):** thêm vùng 5/10/15 phút đi bộ, xe máy trên mạng đường OSM. Chấm điểm vẫn dùng bán kính 400 m.
10. **Chỉ đường (tuần 4 mục 6):** WeMap chỉ trả tuyến ô tô; đi bộ và xe máy dùng mạng OSM.
11. **JavaScript (tuần 3 mục 4):** không còn duy nhất `map.js`, hiện có 12 tệp JavaScript thuần; điểm số vẫn do backend tính.
12. **Tuần 5:** đăng nhập dùng phiên lưu trong database, không dùng JWT; PDF dùng ReportLab, không dùng WeasyPrint; triển khai trên Vercel và Neon.
13. **Giá đồ uống:** dùng iPOS 2024 (52,3% ưu tiên dưới 35.000đ mỗi món). Nếu nhắc số nửa đầu 2026 (29,44%) thì ghi rõ hai số đo khác nhau.
14. **Dân số:** phường dùng số tham chiếu trong đề án 2025, không dùng WorldPop. Dân số Hà Nội có hai số: 8.807.523 (cộng 126 xã/phường theo đề án) và 8.857.530 (Cục Thống kê, dùng ở cấp tỉnh). Dùng số nào thì ghi nguồn đó.
15. **Lược đồ dữ liệu (tuần 3 mục 5):** không có bảng `grid_cell` và `survey_response`; lưới nằm trong tệp dữ liệu. Bỏ các cột `price_range`, `open_hours`, `verify_status`, `brand` khỏi mô tả, hoặc ghi là hướng phát triển.
16. **Độ nhạy (tuần 4 mục 2):** ghi ±20% từng trọng số, 7 kịch bản, nhóm 5 đầu; không ghi ±10 điểm % và top 10.
17. **So sánh và trọng số (tuần 4 mục 4):** so sánh tối đa 5 xã/phường, không phải 5 ô; kéo trọng số không đổi màu lưới.
