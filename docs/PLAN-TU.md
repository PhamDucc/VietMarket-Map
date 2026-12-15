# Kế hoạch chi tiết phần việc của Lê Đình Tú

Ngày lập: **14/12/2026**. Nguồn phạm vi: [worklog.md](../worklog.md), mục “Lê Đình Tú: dữ liệu và triển khai”; yêu cầu nghiệm thu: [PLAN.md](../PLAN.md) và [mapping-bao-cao.md](reports/mapping-bao-cao.md).

**Trạng thái cập nhật 15/12/2026:** đã triển khai schema, ranh giới hành chính, phạm vi Cầu Giấy, lưới 250 m, đường chính OSM và dân số cấp tỉnh. Dữ liệu được nạp thử trên DB riêng `vmm_t03_test`; DB dự án chưa thay đổi. Bộ kiểm tra backend hiện có 151 test qua. Đã bổ sung pipeline đầu vào Q/A/C và metadata nguồn, nạp thử 82 ô; cả bốn chỉ số vẫn null do OSM partial và không khảo sát. Độ phủ OSM còn partial, raster có nodata, hiệu lực lịch sử của hình học còn cần đối soát. API lưới và giao diện còn chờ tích hợp; quy tắc ô kề cần thống nhất với Ánh. Phần schema còn chờ review/merge và tích hợp migration 0003. Pipeline tính chỉ số đã có code/test; dữ liệu Q/A/C đủ độ phủ và tích hợp với Ánh còn mở. Đã chuẩn hóa và nạp thử 8 chỉ tiêu báo cáo Q&Me vào market_insights; API thông tin khách hàng đã có code/test và mẫu response; giao diện còn chờ Tùng. Đã nhận diện thương hiệu từ tag OSM cho 22/141 cafe trong phạm vi và chuẩn bị 7 nhóm ID ứng viên; kiểm chứng chuỗi của Ánh còn mở. Các công việc đo hiệu năng, triển khai và CI còn mở. Những lựa chọn ghi “đề xuất” chưa phải quyết định đã có trong báo cáo.

**Quy ước tài liệu:** ghi chú triển khai riêng từng công việc chỉ lưu cục bộ, không commit/push lên GitHub. GitHub giữ kế hoạch này và các tài liệu tổng quan. Nội dung tài liệu gọi công việc bằng tên đầy đủ để mọi thành viên hiểu được, không dùng mã bước viết tắt.

## 1. Phạm vi và kết quả cần bàn giao

Worklog giao Tú **14 đầu việc P0**, được tổ chức thành **13 nhóm công việc** trong tài liệu này: nạp dân số tỉnh và API vùng gộp dân số (2 giờ) và API vùng (1,5 giờ). Tổng ước lượng là **36 giờ**: ngày 1 là 12,5 giờ, ngày 2 là 12,5 giờ, ngày 3 là 11 giờ. Ba việc P1 ở mục 8 có tổng 3 giờ, chỉ làm sau P0 và không nằm trong 36 giờ này. Đây là giờ công ước lượng, chưa tính chờ dữ liệu, phản hồi, tải nguồn hay xử lý sự cố hạ tầng; không phải cam kết hoàn tất trong từng khung giờ.

Kết quả cuối phần Tú:

- Schema bổ sung cho lưới, báo cáo thị trường, đường và metadata POI; nâng cấp được từ database hiện có.
- Ranh giới theo mã hành chính, quan hệ cả nước → tỉnh → phường thí điểm; dân số đúng nguồn và kỳ.
- Lưới 250 m tại Cầu Giấy, dữ liệu đầu vào Q/A/C/D và thông tin phục vụ đánh giá độ tin cậy.
- Pipeline thống kê khách hàng từ báo cáo công khai và chuẩn hóa thương hiệu POI; API tách tham khảo thị trường khỏi dữ liệu khảo sát địa phương còn thiếu.
- Cấu hình triển khai production, link HTTPS, kết quả đo thời gian phản hồi và CI đã kiểm tra.
- Bằng chứng chạy thật, tài liệu nguồn và hướng dẫn chạy lại từng pipeline.

**Ranh giới trách nhiệm:** Ánh sở hữu percentile rank cuối cùng của Q/A/C/D, công thức S, phân loại độ tin cậy, API lưới/vị trí/tìm kiếm, tài khoản/dự án/PDF và script kiểm chứng chuỗi. Tùng sở hữu template, `map.js`, Marker, WeRouting, gom cụm, giao diện khách hàng và Playwright. Tú cung cấp dữ liệu, hợp đồng đầu vào và kiểm thử phần mình; không thay phần việc của hai người trong kế hoạch này. Trong `backend/app/api/`, Tú chỉ sửa `v1/endpoints/regions.py`, `pois.py`, `survey.py` theo ngoại lệ cụ thể của bảng phân vùng; `deps.py` và `v1/router.py` thuộc Ánh.

**Phạm vi cập nhật 15/12/2026:** nhóm chỉ dùng dữ liệu có sẵn, không phát phiếu, phỏng vấn hoặc đi thực địa. Chuẩn hóa báo cáo khách hàng và chuẩn hóa thương hiệu thay nhiệm vụ trong cùng ngân sách 4/3 giờ, cần ước lượng lại khi triển khai. P1 chỉ làm sau P0. Báo cáo gốc còn yêu cầu khảo sát nên ghi chưa thực hiện, không coi tài liệu thứ cấp là đáp ứng yêu cầu ấy.

## 2. Hợp đồng kỹ thuật trước khi viết migration

**Cơ sở thiết kế ngày 14/12/2026:** schema 0001, pipeline và hợp đồng trong `worklog.md`. Phân công, endpoint, bốn ID chỉ số và mốc bàn giao lấy theo worklog; các bảng phụ và công thức chi tiết là thiết kế triển khai bổ sung. Các hệ số ở mục 2.4 là đề xuất cần Tú chốt và bàn giao cho Ánh trước khi tích hợp, chưa phải phương pháp đã được kiểm chứng. Migration 0002 đã có và đã chạy trên database test vmm_t01_test; chưa áp lên DB dữ liệu thật. Những đầu vào phải kiểm chứng bằng nguồn thật được ghi riêng ở mục 2.5. Thời gian thực hiện nằm trong các công việc từ chuẩn bị schema và hợp đồng dữ liệu đến chuẩn hóa báo cáo khách hàng, không cộng thêm vào 36 giờ ước lượng.

### 2.1. Cách lưu chỉ số ô lưới

Hiện `indicator_values.geo_code` có khóa ngoại tới `admin_units.geo_code`. Hợp đồng trong worklog ghi `geo_code = cell_id` nên **chưa thể áp dụng trực tiếp**. Không bỏ khóa ngoại và không thêm ô lưới vào `admin_units` chỉ để vượt ràng buộc: các truy vấn hồ sơ, dân số và thống kê hành chính đang đọc toàn bộ bảng này.

**Quyết định:** giữ `indicator_values` làm bảng chỉ tiêu chung và giữ nguyên hợp đồng `geo_code = cell_id` của worklog. Migration 0002 tạo `geo_entities(geo_code PRIMARY KEY, entity_type CHECK IN ('admin', 'grid'))`, chuyển khóa ngoại `indicator_values.geo_code` từ `admin_units` sang bảng này:

- Upgrade backfill toàn bộ mã trong `admin_units` thành `entity_type='admin'` **trước** khi thay FK của `indicator_values`; không đổi giá trị chỉ tiêu cũ.
- `admin_units.geo_code` và `grid_cell.cell_id` tham chiếu `geo_entities`. Để DB tự kiểm tra loại, mỗi bảng con có cột loại cố định bằng `CHECK` (`admin` hoặc `grid`) và FK ghép `(geo_code, entity_type)` tới cặp `UNIQUE` tương ứng trong `geo_entities`; `grid_cell.geo_code` vẫn trỏ tới `admin_units.geo_code` của phường cha. Cột loại là kỹ thuật nội bộ, không đưa ra API.
- Trigger DB đăng ký mã trước INSERT/UPDATE hành chính/lưới để loader cũ tương thích; FK ghép kiểm tra loại mã. Loader mới dùng cùng quy tắc và transaction. Khi xóa địa bàn/ô, xóa chỉ tiêu và tham chiếu phụ thuộc theo thứ tự, rồi xóa mã registry trong cùng transaction. Không tự đổi loại của mã đã tồn tại.
- Chỉ tiêu hành chính được đọc bằng JOIN `admin_units`; chỉ tiêu lưới bằng JOIN `grid_cell`. Query không dùng riêng `geo_entities` như danh sách địa bàn, vì registry không mang hình học hay cấp hiển thị.
- Mã ô có tiền tố/phiên bản ổn định và không thể trùng mã hành chính; migration/test kiểm tra tình huống mã trùng.
- Downgrade về 0001 **chỉ trên DB test**: xóa chỉ tiêu ô và bảng ô trước, khôi phục FK hành chính rồi bỏ `geo_entities`. Trước khi hạ, test đảm bảo chỉ tiêu hành chính cũ vẫn còn.

Ánh dùng hợp đồng này khi viết repository lưới và `0003` có `down_revision='0002'`. Nếu nhóm sau đó đổi sang bảng chỉ tiêu ô riêng thì phải sửa đồng thời hợp đồng worklog, migration và test consumer; không để hai cách đọc cùng tồn tại.

### 2.2. Các chi tiết schema đã có hoặc còn thiếu

- `indicator_values.quality_flag` và `geography_version` **đã có ở migration 0001**; không thêm trùng như dòng tóm tắt trong worklog.
- `pois.verified` đang được view, service và test sử dụng. Migration thêm `verify_status`; dữ liệu chưa có bằng chứng luôn unverified. Với verified=true lịch sử chỉ chuyển confirmed_open khi có bằng chứng truy nguyên, nếu thiếu phải đối soát và ghi trạng thái chưa xác nhận; **giữ cột `verified` trong 0002** để API/test cũ tiếp tục chạy. Loader cập nhật cả hai cột nhất quán; xóa cột cũ chỉ bằng migration sau khi mọi consumer đã đổi.
- Migration 0002 thêm `roads` (tuyến OSM), `data_coverage` (phạm vi/kỳ/trạng thái lần tải) và `grid_metrics` (thành phần chỉ số, cỡ mẫu, nguồn, phương pháp) bên cạnh `grid_cell`, `market_insights`. Đây là các bảng phụ để thực hiện các việc các công việc từ nạp đường chính OSM đến chuẩn hóa báo cáo khách hàng; chúng không thay bốn chỉ tiêu `q_raw/a_raw/c_raw/d_raw` trong `indicator_values`.
- `sources.updated_at` hiện bị cập nhật khi chạy loader; đây không thể tự động được coi là ngày đo dữ liệu. Bổ sung `accessed_at`, giữ ngày quan sát và ngày xác minh riêng.
- Chỉ sửa schema bằng migration **mới**; không sửa `0001_initial.py`. `0002` có `down_revision='0001'`; migration tài khoản/dự án `0003` của Ánh nối vào `0002`.

### 2.3. Phạm vi không gian và đơn vị

**Quyết định phạm vi:** một phường Cầu Giấy có mã và `valid_from` xác minh được từ danh mục hành chính sau sắp xếp; hình học phải mang nguồn/giấy phép riêng. Chưa có file ranh giới chính thức trong repo, nên chưa khóa một con số BBOX hoặc mã hành chính vào code. Chỉ khi chuẩn hóa mã và ranh giới hành chính kiểm tra được mã, hình và hiệu lực mới thực hiện giới hạn phạm vi Cầu Giấy và nạp dữ liệu trên dữ liệu thật.

- `analysis_geom`: đúng polygon phường, dùng để chọn ô lưới và báo cáo kết quả. `fetch_geom`: `ST_Buffer(analysis_geom::geography, 800)::geometry`, dùng lấy POI/đường ngoài mép phường. BBOX của `fetch_geom` chỉ là **khung tải**, nên các điểm ở góc khung mà ngoài vùng đệm phải được lọc/ghi nhận đúng. Bán kính 800 m là mức tối thiểu theo phân tích vị trí trong worklog.
- Pipeline ranh giới chọn duy nhất mã phường mục tiêu; nguồn tỉnh/cả nước do chuẩn hóa mã và ranh giới hành chính nạp riêng. Không dùng BBOX để quyết định danh sách phường, vì khung chữ nhật có thể chứa nhiều phường.
- CLI `osm` tách tham số `--ward-code` (địa bàn phân tích), `--bbox` (ghi đè vùng tải khi cần) và `--admin-level` sau khi `--probe` xác nhận cấp OSM. `worldpop` có `--ward-code`; mặc định không chạy trên tỉnh hoặc `VN`. Giá trị env tương ứng phải thống nhất trong compose và CLI.
- Lưới dựng trong **EPSG:32648 (WGS84 / UTM zone 48N)**, đơn vị mét, sau đó `ST_Transform` về EPSG:4326 để lưu/trao đổi với bản đồ. Nếu nguồn ranh giới là VN-2000, phải xác định CRS gốc rồi chuyển tọa độ thật; không chỉ gán nhãn 4326.
- Tọa độ API/GeoJSON là `[kinh độ, vĩ độ]`; BBOX CLI hiện là `south,west,north,east`, còn API POI nhận `west,south,east,north`. Hàm chuyển đổi phải đặt tên theo định dạng và có test đảo thứ tự.
- Khi thêm tỉnh và cả nước, truy vấn ước tính dân số trong đa giác hiện ở `backend/app/repositories/stats.py` phải lọc `level='xa_phuong'` hoặc chọn đúng một cấp dữ liệu; nếu không các vùng chồng nhau bị cộng lặp. Tỉnh không có POI được phủ dữ liệu phải được ghi “chưa có dữ liệu”, không hiểu `n_cafe=0` là không có quán.

### 2.4. Hợp đồng chỉ số với Ánh

**Bản ghi chuẩn:** `indicator_values(indicator_id, geo_code=cell_id, geography_version=grid_version, period, value, unit, source_id, observation_status, quality_flag)`. Chỉ tiêu và các thành phần số trong `grid_metrics` cùng dùng `cell_id`, `period`, `grid_version`, `method_version`; dữ liệu từ hai phiên bản không được ghép vào một điểm. Bộ bốn ID là `q_raw`, `a_raw`, `c_raw`, `d_raw`. Tú chốt hợp đồng và ghi dữ liệu; Ánh chỉ đọc các chỉ số thô, chuẩn hóa rồi tính S. Các phép kết hợp Q/A/C dưới đây là **đề xuất để làm rõ phần worklog chưa quy định hệ số**, không phải yêu cầu nguyên văn của worklog.

- **Q:** Tú lưu `population_cell` (người, WorldPop ước tính), `education_400m`, `office_400m` (điểm OSM) riêng. Vì đơn vị không cộng thẳng được, `q_raw` là **chỉ số thiết kế không đơn vị**: lấy percentile rank của từng thành phần trên cùng tập ô hợp lệ, rồi `0,5 × rank(population_cell) + 0,25 × rank(education_400m) + 0,25 × rank(office_400m)`. Hệ số là giả thuyết, không phải số người/khách đã đo. Theo worklog mới, Ánh percentile rank `q_raw` thêm một lần trên tập ô hợp lệ trước khi tính S; các thành phần gốc vẫn lưu để đổi công thức sau này. Thiếu WorldPop thì Q null và độ tin cậy giảm, không coi dân số bằng 0.
- **A:** Tú lưu khoảng cách tới đường chính và trạm xe gần nhất theo mét. `a_raw = 0,5 × 400/(400 + road_m) + 0,5 × 400/(400 + transit_m)`; giá trị lớn nghĩa là tiếp cận tốt hơn. Hệ số 0,5 và mốc 400 m là giả thuyết thiết kế. Thiếu một nguồn thì A null; không thay khoảng cách thiếu bằng 0. Ánh percentile rank A trên cùng tập ô trước khi tính S.
- **C:** Tú lưu số quán trong 400 m và `c_raw = Σ 1/(1 + d_m/400)` cho quán nằm trong bán kính, với `d_m` tính từ điểm đại diện ô. Quán gần hơn gây áp lực lớn hơn. Chỉ tính quán chưa bị xác minh đóng/sai; giữ ID để có thể loại cửa hàng chuỗi khi Ánh kiểm chứng. Ánh percentile rank C rồi trừ khỏi S.
- **D:** không có khảo sát theo ô trong phạm vi mới; d_raw giữ null, sample_size=0. Không gán tỷ lệ Q&Me hoặc số người nghiên cứu bên ngoài vào ô. Ánh chốt chính sách thiếu D và phiên bản phương pháp; trước khi có chính sách, điểm cần D trả null. Không thay D bằng 0 hoặc tự phân phối trọng số của D.
- Q/A/C/D dùng cùng danh sách ô của `grid_version`. Quy tắc percentile rank thống nhất: bỏ null, cùng giá trị nhận cùng thứ hạng thấp nhất (`RANK`), `100 × (rank - 1)/(n - 1)` với `n > 1`; nếu chỉ một ô có dữ liệu thì gán 50 và ghi cờ không đủ ô để so sánh. Tú dùng quy tắc này cho ba thành phần Q; Ánh áp dụng cho các chỉ số có dữ liệu; D null phải được xử lý theo chính sách thiếu dữ liệu, không đưa vào percentile như số 0. Ghi quy tắc vào `method_version`.
- Tú cung cấp cho Ánh số phiếu bằng 0, D null, số quán `confirmed_open`/tổng quán trong 400 m, ngày quan sát gốc, trạng thái dữ liệu và độ phủ. Tỷ lệ xác minh quán không dùng tổng POI các loại; ngày chạy ETL không được coi là ngày nguồn.
- `q_raw` kết hợp WorldPop và OSM nên `observation_status='modeled'`; `a_raw`/`c_raw` chỉ `observed` khi nguồn phủ đủ và không trộn dữ liệu demo; D thiếu dữ liệu, không gắn nhãn survey đã thu thập. Mỗi dòng có `source_id` của nguồn tổng hợp và `quality_flag`/metadata ghi các nguồn thành phần. Thiếu độ phủ: giá trị null và lý do, không dùng 0.
- Ánh sở hữu công thức S và cách hiển thị thang điểm. Công thức trong báo cáo có khoảng lý thuyết −20 đến 80 nếu Q/A/D/C ở thang 0–100; chú giải “0–100” chưa khớp. Khi triển khai phải chốt phép chuyển thang và ghi trong API/chú giải, không âm thầm đổi dữ liệu thô.

**Điều kiện tích hợp:** tính Q/A/C và độ tin cậy giao fixture gồm ô đủ dữ liệu, ô thiếu WorldPop, ô không quán nhưng phủ đủ nguồn, ô không phủ nguồn, và ô có quán sát ranh 400 m. Ánh kiểm tra điểm, độ tin cậy và API bằng đúng fixture này. Việc rank các thành phần Q rồi rank `q_raw` là hệ quả của đề xuất kết hợp Q trong tài liệu này; worklog không bắt buộc bước rank thành phần. Tú cần chốt cách kết hợp và bàn giao ví dụ tính tay cho Ánh trước khi tích hợp. Nếu đổi theo kiểm chứng, tăng `method_version` và tính lại, không sửa lịch sử im lặng.

### 2.5. Đầu vào cần có và việc vẫn làm được khi thiếu

- **Ranh giới/danh mục mã:** đã tải danh mục tỉnh/phường mốc 01/07/2025 và ranh giới OSM vào data/raw/admin. Cần đối chiếu mã với tên/phiên bản OSM, kiểm tra hình học, độ phủ và nguồn; hình học OSM không phải bản ranh giới chính thức.
- **Dân số:** đã có Excel dân số 34 tỉnh năm 2025 và WorldPop R2025A 2025 trong data/raw/population. Cần chuẩn hóa nghìn người sang người, tách vùng/cả nước khỏi 34 tỉnh và xử lý chênh lệch làm tròn; dữ liệu raster vẫn là modeled.
- **Báo cáo khách hàng:** đã có PDF Q&Me trong `data/raw/market_reports/`; cần trích và kiểm tra nguồn/trang/phạm vi/kỳ trước khi nhập. Không thu phiếu và không cần raw/survey.
- **Thương hiệu POI:** dùng tag OSM và mapping có bằng chứng; giữ unverified khi chưa kiểm tra. Không cần CSV thực địa hoặc raw/verification.

- **Triển khai:** cần môi trường máy chủ, quyền truy cập, tên miền/DNS và phạm vi token WeMap. Khi chưa có, hoàn thiện image, compose production, runbook và smoke test cục bộ. Kiểm tra lại Docker/PostGIS khi bắt đầu chạy migration và integration test; xử lý xung đột PROJ đã thấy khi đọc raster trên máy nếu dùng môi trường cục bộ.
- Không cần đọc hay chép giá trị `WEMAP_ACCESS_TOKEN` vào tài liệu kế hoạch. Khi triển khai, dùng cơ chế biến môi trường hiện có.

## 3. Ngày 1 — Schema và nền dữ liệu (14/12, 12,5 giờ)

### 1. Migration 0002 và hợp đồng dữ liệu — P0, 3 giờ

**Đầu vào:** schema 0001 và các quyết định ở mục 2. **Bàn giao:** migration sẵn sàng cho Ánh review trước 12:00 theo worklog; việc merge do nhóm thực hiện.

**File dự kiến:** `backend/alembic/versions/0002_spatial_market.py`; các loader trong `backend/pipelines/load/`; repository thuộc `regions`, `pois`, `survey`, `stats` của Tú nếu cần tương thích schema; `backend/tests/integration/test_migrations.py`. Repository chấm điểm/lưới và nghiệp vụ của Ánh do Ánh cập nhật theo hợp đồng migration.

- [x] Triển khai `geo_entities` và khóa ghép kiểm tra loại theo mục 2.1; đưa schema và fixture cho Ánh dùng trước khi viết repository lưới.
- [x] Tạo `grid_cell`: `cell_id`, phường cha `geo_code`, chỉ số hàng/cột, `grid_version`, hình học phần ô nằm trong phường và điểm đại diện để đo khoảng cách; unique theo phường/phiên bản/hàng/cột.
- [x] Tạo `market_insights` lưu thống kê thứ cấp và metadata nguồn/phạm vi/kỳ/cỡ mẫu nghiên cứu; không tạo survey_response hoặc purchase_reasons trong phạm vi hiện tại.
- [x] Thêm `brand`, `verify_status`, `price_range`, `open_hours`, `verified_at` và nguồn xác minh cho POI; giữ `observed_at` đúng nghĩa ngày nguồn ghi nhận.
- [x] Đề xuất trạng thái POI: `unverified`, `confirmed_open`, `closed`, `invalid`. Quy định rõ `closed`/`invalid` không tham gia cạnh tranh hiện tại; trường hợp chỉ sai tọa độ cần sửa và kiểm tra lại, không tự coi đã đóng.
- [x] Đối soát verified lịch sử: chỉ giữ confirmed_open khi có bằng chứng; nếu thiếu thì unverified và ghi lại chuyển đổi. Không bịa verified_at; loader cập nhật boolean tương thích theo trạng thái đã đối soát.
- [x] Tạo `roads` chứa mã OSM ổn định, loại đường, tên, geometry tuyến, nguồn/ngày nguồn; tạo `data_coverage` ghi vùng/phạm vi, lớp dữ liệu, đợt tải và trạng thái hoàn tất.
- [x] Tạo `grid_metrics` theo ô/kỳ/phiên bản phương pháp để lưu các thành phần ở tính Q/A/C và độ tin cậy và cỡ mẫu ở chuẩn hóa báo cáo khách hàng; các số cần lọc là cột có kiểu rõ ràng, danh sách nguồn/cảnh báo là metadata. Q/A/C/D cuối cùng vẫn ghi `indicator_values` theo hợp đồng đã chốt.
- [x] Bổ sung `sources.accessed_at`; tận dụng `quality_flag`, `geography_version` sẵn có.
- [x] Đặt GIST trên hình học mới và biểu thức geography, có integration test kiểm tra chỉ mục tồn tại. EXPLAIN truy vấn tính Q/A/C và độ tin cậy trên dữ liệu thật còn chờ tính Q/A/C và độ tin cậy, không đánh đã tối ưu truy vấn.
- [x] Nâng cấp view thống kê để loại quán đóng/không hợp lệ và bảo toàn các trường API đang dùng. Không sửa nội dung 0001; migration mới thay view khi cần.
- [x] Viết `downgrade` theo thứ tự phụ thuộc, kiểm tra nâng từ 0001 có dữ liệu, hạ về 0001 và nâng lại trên DB test riêng.

**Đạt khi:** dữ liệu hành chính cũ còn nguyên sau upgrade; ghi/đọc được chỉ tiêu ô qua khóa đúng; thống kê thứ cấp có nguồn và phạm vi; trạng thái xác minh chuyển tiếp đúng; chỉ có một Alembic head sau khi ghép với 0003; test API cũ vẫn qua hoặc thay đổi đã được Ánh/Tùng nhận rõ.

**Bằng chứng:** `alembic history/current`, kết quả test migration, schema và fixture tối thiểu cho Ánh. Ghi chi phí bổ sung nếu xử lý registry/loader vượt 3 giờ; không bớt test migration để giữ ước lượng.

**Kết quả chuẩn bị schema và hợp đồng dữ liệu ngày 15/12/2026:** migration `0002_spatial_market.py`, test `backend/tests/integration/test_migrations.py`, fixture seed tương thích và hợp đồng bàn giao (tài liệu cục bộ). Backend ruff/format/mypy qua; toàn bộ **39 test backend qua**, gồm 4 ca migration và các API cũ. DB test `vmm_t01_test` ở revision 0002, Alembic hiện có một head 0002. Không chạy upgrade trên DB dự án. Review/merge, tích hợp 0003 và kiểm tra EXPLAIN dữ liệu thật chưa thực hiện.

### 2. Phạm vi Cầu Giấy và nạp lại dữ liệu có kiểm soát — P0, 1,5 giờ

**Phụ thuộc:** chuẩn hóa mã và ranh giới hành chính cung cấp ranh giới và mã chính thức. Có thể chuẩn bị cấu hình trước; chỉ nạp chính thức sau khi chốt ranh giới.

**File dự kiến:** `docker-compose.yml`, `backend/pipelines/run.py`, `backend/pipelines/load/osm.py`, `backend/pipelines/load/population.py`, `backend/pipelines/extract/worldpop.py`, `README.md`.

- [x] Lấy envelope từ hình phường + buffer, thống nhất compose/CLI; vẫn cho phép env/CLI ghi đè và log phạm vi.
- [x] Phân biệt analysis_geom và fetch_geom có đệm 800 m; lưu cả hai, bbox và vùng thực nhận trong metadata đợt tải.
- [x] Thêm `--ward-code`, mặc định 00166; OSM và WorldPop không tự xử lý mọi đơn vị sau khi có tỉnh/VN.
- [x] Kiểm kê DB vmm revision 0001: 12 vùng demo, 628 POI, 12 chỉ tiêu, một nguồn; không có mã OSM cũ/dự án/phiếu. Có dump đầy đủ, đã phục hồi thử DB riêng và đối chiếu số bản ghi. Không đổi DB dự án.
- [x] POI upsert theo osm_id; giữ ID, brand/metadata/xác minh và điểm nguồn khác; vắng trong lần tải không tự coi đã đóng. Test bảo toàn dữ liệu qua lần nạp lại.
- [x] WorldPop upsert đúng mã/kỳ; giữ dữ liệu ngoài phạm vi và nguồn khác. Thiếu ô thì đúng mã/kỳ nhận NULL với quality_flag, không thay nodata bằng 0.
- [x] Loader ranh giới không xóa địa bàn vắng trong batch; CLI OSM giữ catalog chuẩn hóa mã và ranh giới hành chính, không tải lại danh sách phường bằng bbox.
- [x] Đã chạy probe trên raw phường và gọi Overpass trực tiếp; vùng tải có relation cấp 6 và tổ dân phố cấp 9. Cầu Giấy relation 19335053 là cấp 6; mặc định CLI/compose đổi sang 6.
- [ ] Nạp lại OSM, WorldPop của phường; refresh thống kê sau khi transaction ghi dữ liệu thành công; lưu số nhập/cập nhật/bỏ qua và cảnh báo.

**Đạt khi:** phạm vi hành chính là phường mục tiêu; POI vẫn phủ các vòng 800 m ở mép; nhập lại không nhân bản và không mất `brand`/xác minh; dữ liệu ngoài phạm vi không bị xóa; dân số ghi `modeled`.

**Kết quả giới hạn phạm vi Cầu Giấy và nạp dữ liệu ngày 15/12/2026:** xem bàn giao và lệnh chạy (tài liệu cục bộ). Trên DB riêng, raw cũ cho 596 POI trong buffer và 981 đường giao vùng tải; coverage=partial do thiếu bằng chứng bbox raw. WorldPop có 476/491 ô hợp lệ nên population=NULL, modeled, coverage=partial. Đã thử tải lại Overpass với POST/GET và endpoint dự phòng nhưng nguồn trả lỗi; không đánh đạt phủ đủ 800 m. Ruff/format/mypy và 61 test qua. DB dự án giữ nguyên và có backup đã thử phục hồi. Chưa nạp chính thức hoặc chốt nghiệm thu giới hạn phạm vi Cầu Giấy và nạp dữ liệu; dựng lưới 250 m và dân số theo ô có thể chuẩn bị cấu trúc lưới, còn dân số theo ô cần giữ cờ thiếu dữ liệu.

### 3. Ranh giới tỉnh, mã chính thức và quan hệ hành chính — P0, 4 giờ

**Phụ thuộc:** chuẩn bị schema và hợp đồng dữ liệu. **Bàn giao:** ranh giới và mapping cho Tùng/Ánh trước 21:00 ngày 1, cùng dựng lưới 250 m và dân số theo ô.

**File dự kiến:** `backend/pipelines/extract/admin_boundaries.py`, `transform/admin_boundaries.py`, `load/admin_boundaries.py`, `run.py`; `docs/data-sources.md`; fixture và test tương ứng.

- [x] Lập manifest nguồn: URL, ngày lấy theo ghi chép, phiên bản kết hợp, CRS và checksum. Đối chiếu đủ 34 tỉnh với XLS danh mục chính thức; giấy phép tái sử dụng danh mục chưa rõ được ghi là chưa xác định, hình OSM theo ODbL 1.0.
- [x] Tách tính chính thức của mã và của hình học: gắn mã đúng vào hình học OSM không làm hình học trở thành ranh giới chính thức.
- [x] Chuẩn hóa mã dạng chuỗi, giữ số 0 đầu; pin relation OSM và kiểm tra tên/cấp. Đã lưu mapping 35 relation → mã dự án, không phải bảng đối chiếu hành chính cũ–mới toàn quốc.
- [x] Validate CRS, tọa độ, polygon/multipolygon, hình rỗng, hình không hợp lệ, mã trùng và ngưỡng diện tích; sửa hình học có log khi bật cờ. Cả 35 hình raw hợp lệ, không cần sửa; diện tích hình OSM không được coi là diện tích đất liền.
- [ ] Nạp tỉnh cấp `tinh` và Cầu Giấy cấp `xa_phuong`; điền `parent_code`, `valid_from`, `geography_version` từ nguồn đã xác nhận.
- [ ] Tạo đơn vị `VN` và quan hệ cha ngay trong bước cấu trúc này để nạp dân số tỉnh và API vùng chỉ còn nạp dân số; hình học cả nước lấy từ hợp các tỉnh của cùng bộ ranh giới, ghi cách tạo và kiểm tra các phần đảo trong nguồn.
- [x] Loader chuyển mã và chỉ tiêu trong transaction, có dry-run rollback; chặn trùng khóa, hình khác và FK phụ thuộc có nguy cơ cascade. Test chứng minh không mất dữ liệu; chuyển mã DB dự án còn chờ kiểm kê giới hạn phạm vi Cầu Giấy và nạp dữ liệu.
- [x] Kiểm tra API `/regions?level=&parent=` trả đúng cây hành chính, hồ sơ không trộn cấp; đã ghi bàn giao yêu cầu Tùng gửi `level`, chưa tích hợp frontend.
- [x] Thống kê dân số polygon chỉ cộng `xa_phuong`; test thêm tỉnh và `VN` không cộng lại dân số phường.
- [ ] Với khu vực chưa có POI chi tiết, trả/ghi độ phủ rõ ràng để frontend hiện “chưa có dữ liệu”; không dùng 0 quán để ám chỉ tỉnh đó không có quán. Phối hợp Ánh/Tùng nếu schema hiển thị phải đổi.
- [ ] Nếu chưa có quyền dùng hình học thật, dùng hình học tổng hợp do nhóm tạo hoặc nguồn đã được phép, gắn `demo`/“minh họa”. **Nhãn demo không thay thế quyền sử dụng nguồn.** Không đánh đạt nghiệm thu dữ liệu chính thức.

**Đạt khi:** số đơn vị khớp danh mục được kiểm tra; mã, cha, hiệu lực truy ngược được tới nguồn; không mất dữ liệu khi đổi mã; `/regions` lọc cấp đúng; thống kê vùng không đếm trùng các cấp.

**Kết quả chuẩn hóa mã và ranh giới hành chính ngày 15/12/2026:** xem bàn giao và hướng dẫn chạy (tài liệu cục bộ). Đã nạp thử và chạy lại 36 đơn vị trên DB riêng, không đổi DB dự án. Đã bổ sung `poi_coverage_status` và ghi chú API; phần hiển thị thuộc Tùng còn mở. `valid_from` để NULL vì chưa xác minh hiệu lực hình học OSM; phiên bản ghi riêng mốc danh mục 2025 và mốc tải OSM 2026, chưa khẳng định chúng tương thích lịch sử. Hình `VN` union giữ các phần rời của nguồn; kiểm chứng đầy đủ đảo và diện tích đất liền chưa thực hiện. Vì vậy chuẩn hóa mã và ranh giới hành chính chưa đánh hoàn tất nghiệm thu; phần nền đủ để tiếp tục giới hạn phạm vi Cầu Giấy và nạp dữ liệu.

### 4. Lưới 250 m ổn định và dữ liệu dân số theo ô — P0, 3 giờ

**Phụ thuộc:** chuẩn bị schema và hợp đồng dữ liệu, chuẩn hóa mã và ranh giới hành chính. **File dự kiến:** `backend/pipelines/transform/grid.py`, `load/grid.py`, `run.py`; mở rộng bộ đọc WorldPop; test lưới/raster.

- [x] Lưu phiên bản/CRS/gốc (0,0)/kích thước trong metadata nguồn; ID theo mã phường, phiên bản, hàng/cột.
- [x] ST_Transform → ST_SquareGrid trong EPSG:32648 → cắt phần giao diện tích dương → lưu EPSG:4326.
- [x] Lưu geometry phần giao, kiểm tra ô trong 250 m và ô biên theo diện tích thực; không ép ô biên đủ 62.500 m².
- [x] Lưu điểm đại diện: tâm ô đầy đủ nếu được phần giao bao phủ, nếu không PointOnSurface; test điểm nằm trong ô.
- [ ] Quy định ô kề bằng hàng/cột, đề xuất 8 ô kề chung cạnh hoặc đỉnh cộng ô hiện tại; chỉ lấy ô cùng phiên bản và phường. Thống nhất với Ánh trước khi tính D.
- [x] Chạy lại cùng phiên bản không đổi ID; từ chối thay tập ô/hình/metadata. Phiên bản mới giữ ô/chỉ tiêu cũ và xuất mapping diện tích giao trong report; chưa tự chuyển dự án.
- [x] Chung mask tâm pixel với tổng phường; mỗi pixel gán duy nhất bằng floor theo UTM48N, kể cả tâm đúng cạnh.
- [x] Lưu dân số/tỷ lệ tâm hợp lệ/kỳ/nguồn/hash/method; pixel 0 hợp lệ khác nodata; ô thiếu hoặc không có tâm nhận NULL.
- [x] Không làm tròn từng ô; test raster nhỏ và đối chiếu tổng phần pixel hợp lệ giữa lưới/phường.

**Kiểm thử:** cạnh ô bên trong sai số số học trong CRS mét không quá 0,01 m; các ô không chồng diện tích; hợp các phần ô phủ ranh giới trong sai số đã ghi; ID không đổi qua hai lần chạy; dữ liệu raster nhỏ biết trước cho tổng đúng, không đếm đôi pixel biên; null/zero phân biệt được.

**Đạt khi:** Ánh có ô, điểm đại diện, phiên bản, quan hệ cha và fixture tối thiểu; Tùng có mẫu GeoJSON để phát triển giao diện trong khi API lưới do Ánh hoàn thiện.

**Kết quả dựng lưới 250 m và dân số theo ô ngày 15/12/2026:** bàn giao và lệnh chạy (tài liệu cục bộ). Đã tạo/nạp lại 82 ô trên DB riêng; 70 ô có dân số, 5 ô nodata, 7 ô không nhận tâm pixel; các ô thiếu giữ NULL. Tổng 491 tâm, 476 hợp lệ, không cộng đôi. Có GeoJSON thật trong processed và fixture tổng hợp nhỏ trong tests/fixtures. Ruff/format/mypy và 68 test backend qua. DB dự án chưa thay đổi; tích hợp API/frontend, chốt ô kề với Ánh và nghiệm thu nguồn đầy đủ còn mở. Phần cấu trúc lưới đủ để tiếp tục nạp đường chính OSM; không đánh Q toàn vùng đủ dữ liệu.

### 5. Nạp trục đường chính từ OSM — P0, 1 giờ

**Phụ thuộc:** chuẩn bị schema và hợp đồng dữ liệu, vùng tải giới hạn phạm vi Cầu Giấy và nạp dữ liệu. **File dự kiến:** mở rộng `backend/pipelines/extract/osm.py`, `transform/osm.py`; thêm `load/roads.py`; nối `run.py`.

- [x] Chốt sáu tag primary/secondary/tertiary và các nhánh _link trong parser; đây là quy tắc dự án, không suy khả năng đi bộ từ highway.
- [x] Extractor dùng out geom meta, giữ toàn tuyến/ID/tên/loại/nguồn; ngày sửa OSM chỉ ghi khi raw có timestamp, không dùng ngày ETL thay thế.
- [x] Chuẩn hóa MultiLineString, từ chối batch có tuyến lỗi/trùng trước khi ghi; upsert giữ phạm vi và không ghi đè nguồn khác. Bổ sung lọc giao dạng đoạn bằng ST_Relate thay vì dựa vào hình giao trung gian.
- [x] Test đường và điểm buýt ngoài phường trong buffer vẫn nạp và đo khoảng cách; bàn giao giới hạn phạm vi tính Q/A/C và độ tin cậy. Raw vẫn partial, chưa chứng minh nguồn đầy đủ.
- [x] Có test parser và nhập lặp, bảo toàn tuyến vắng/nguồn khác, tuyến nằm trong/cắt xuyên/dọc cạnh và chỉ chạm điểm.

**Đạt khi:** tính Q/A/C và độ tin cậy truy vấn được khoảng cách đến đường; bàn giao loại đường và độ phủ. Lớp line/bật tắt trên bản đồ vẫn là P1, chưa chuyển thành phần giao diện của Tú.

**Kết quả nạp đường chính OSM ngày 15/12/2026:** bàn giao nạp đường chính OSM (tài liệu cục bộ). Parser đọc 10.167 way raw; nạp lại hai lần giữ 981 tuyến hợp lệ trên DB riêng, không nhân bản. Cả 981 tuyến thiếu timestamp sửa đối tượng trong raw nên observed_at=NULL; coverage vẫn partial. Ruff/format/mypy và 80 test backend qua. DB dự án không đổi. Phần code đủ bàn giao tính Q/A/C và độ tin cậy, độ phủ đầy đủ còn chờ giới hạn phạm vi Cầu Giấy và nạp dữ liệu; bước kế tiếp nạp dân số tỉnh và API vùng.

## 4. Ngày 2 — Dân số, chỉ số và báo cáo thị trường (15/12, 12,5 giờ)

### 6. Dân số tỉnh, tổng cả nước và API vùng theo cấp — P0, 3,5 giờ

**Phụ thuộc:** chuẩn hóa mã và ranh giới hành chính. **Bàn giao:** API và dữ liệu hợp lệ cho Tùng trước 11:00 ngày 2 theo worklog; 2 giờ dành cho dân số, 1,5 giờ cho API.

**File dự kiến:** `backend/pipelines/extract/population.py` hoặc module `population_province.py`; `load/population.py`; `run.py`; `backend/app/api/v1/endpoints/regions.py`, `app/services/regions.py`, `app/repositories/regions.py`, `app/schemas/regions.py`; test CSV và integration test API; `docs/data-sources.md`.

- [x] Công bố CSV mẫu gồm `geo_code`, `period`, `population`, `unit`, `source_id`, `source_url`, `geography_version`, ghi chú phương pháp; file điền thật nằm trong `data/raw/`.
- [x] Parser giữ mã dạng chuỗi, hỗ trợ UTF-8 BOM, xác nhận đơn vị người/nghìn người. Không dùng cách xóa mọi dấu chấm/phẩy nếu dữ liệu có phần thập phân; quy tắc số phải theo format đã chọn.
- [x] Từ chối mã không thuộc danh mục, giá trị âm/không hữu hạn, cặp mã–kỳ trùng, dòng thiếu nguồn hoặc trộn địa giới. Báo số dòng lỗi và lý do.
- [x] Upsert dân số tỉnh đúng nguồn/kỳ; dùng `observed` cho số công bố. Không trải số tỉnh xuống phường hay ô.
- [x] Tính tổng `VN` chỉ khi đủ toàn bộ tỉnh của danh mục, cùng kỳ, cùng phiên bản và cùng đơn vị. Thiếu tỉnh thì ghi thiếu, không công bố tổng một phần như tổng cả nước.
- [x] Tổng `VN` có nguồn dẫn xuất riêng, `quality_flag` ghi “tổng các tỉnh” và nguồn thành phần. Nếu đầu vào là số công bố thì có thể giữ `observed` kèm phương pháp tổng hợp; nếu có nguồn mô hình/demo thì không gắn toàn bộ tổng là quan sát trực tiếp.
- [x] Khi API chọn bản ghi mới nhất, không để “năm mới nhất từng tỉnh” tạo thành một tổng trộn kỳ. Chốt một kỳ phục vụ bản đồ và trả metadata kỳ đó.
- [x] Mở rộng API `GET /api/v1/regions?level=&parent=` và `GET /api/v1/regions/{geo_code}/profile` cho cấp tỉnh/VN; trả GeoJSON, quan hệ cha và `level` của từng chỉ tiêu. Hai tham số lọc đã có trong endpoint hiện tại, nên tập trung vào dữ liệu, repository, profile và kiểm thử thay vì thêm lại tham số.
- [x] Không sửa `backend/app/api/v1/router.py` của Ánh; endpoint `regions.py` đã được đăng ký. Kiểm thử cả trường hợp tỉnh thiếu số liệu và danh sách lọc đúng cấp/cha.
- [x] Test số 0 đầu, quy đổi đơn vị, trùng/thiếu mã, trộn kỳ và tổng đúng; kiểm tra API hồ sơ tỉnh/VN có nguồn và nhãn cấp dữ liệu.

**Đạt khi:** có số tỉnh và tổng hợp hợp lệ cho một kỳ thống nhất, hoặc API báo rõ thiếu dữ liệu; chạy lại không sinh bản ghi trùng; Tùng có response mẫu cho drill-down.

**Kết quả nạp dân số tỉnh và API vùng ngày 15/12/2026:** đọc 34 tỉnh từ XLSX NSO, đổi nghìn người sang người; tổng VN dẫn xuất 102.345.340, chênh +20 so với dòng cả nước nguồn và được lưu đối soát. Nạp lặp giữ 35 chỉ tiêu trên DB riêng. API trả một kỳ cho tỉnh/VN, có cha/đơn vị/cấp/phiên bản/nguồn, batch thiếu giữ NULL và không phân bổ xuống phường/ô. Ruff/format/mypy và 98 test backend qua. Ghi chú riêng nạp dân số tỉnh và API vùng lưu cục bộ. DB dự án chưa thay đổi; chưa xác nhận sơ bộ/chính thức của nguồn, còn tích hợp frontend do Tùng phụ trách. Bước tiếp theo tính Q/A/C và độ tin cậy.

### 7. Tính Q/A/C và metadata độ tin cậy — P0, 5 giờ

**Phụ thuộc:** các công việc từ giới hạn phạm vi Cầu Giấy và nạp dữ liệu đến nạp đường chính OSM, dân số WorldPop theo ô. **Bàn giao:** cho Ánh trước 14:00 ngày 2 theo worklog; nếu phải làm nạp dân số tỉnh và API vùng trước thì mốc này không khả thi với giờ làm thông thường, xem mục 6.2.

**File dự kiến:** `backend/pipelines/transform/grid_indicators.py`, `load/grid_indicators.py`, `pipelines/run.py`; `backend/tests/integration/test_grid_indicators.py`. Nếu cần repository đọc dữ liệu cho API lưới, Ánh viết trong vùng `grid` của mình.

- [x] Truy vấn theo điểm đại diện đã lưu ở dựng lưới 250 m và dân số theo ô, cùng bán kính và quy tắc trạng thái POI. Dùng `ST_DWithin(...::geography, ...::geography, 400)` để lọc, `ST_Distance` cho khoảng cách mét; đây là bán kính đường thẳng. Nguồn: [ST_DWithin](https://postgis.net/docs/ST_DWithin.html), [ST_Distance](https://postgis.net/docs/ST_Distance.html).
- [x] Lưu các thành phần giải thích: `population_cell`, `education_400m`, `office_400m`, `transit_400m`, `nearest_road_m`, `nearest_transit_m`, `competitors_400m`, số quán xác minh, trạng thái độ phủ, kỳ/ngày và nguồn mỗi thành phần.
- [x] **Q:** lưu dân số ô và số trường/văn phòng riêng; tính `q_raw` bằng 50% percentile dân số + 25% percentile trường + 25% percentile văn phòng theo mục 2.4. Đây là chỉ số thiết kế không đơn vị, không phải dân số hay số khách đã đo. Ánh percentile rank `q_raw` theo hợp đồng worklog mới trước khi tính S.
- [x] **A:** tính `a_raw = 0.5 * 400/(400 + nearest_road_m) + 0.5 * 400/(400 + nearest_transit_m)`, càng gần càng lớn. Hệ số 0,5 và mốc 400 m là giả thuyết thiết kế đã ghi ở mục 2.4; lưu cả hai khoảng cách để đổi cách tính được. Thiếu một lớp thì A null, không tự thay khoảng cách bằng 0.
- [x] **C:** tính `c_raw = sum(1/(1 + distance_m/400))` trên các quán còn hoạt động hoặc chưa xác minh trong bán kính 400 m; quán càng gần càng nặng, quán ngoài vùng không tính. Giữ số quán chưa trọng số để API hiển thị.
- [ ] Thống nhất danh mục đối thủ đồ uống mang đi. Pipeline hiện chỉ có `amenity=cafe`, chưa thể tự coi đã phủ đủ quán trà; ghi độ phủ thực tế hoặc bổ sung tag theo quy tắc đã kiểm tra.
- [x] Đếm số quán `confirmed_open` trên tổng quán đang được tính C cho tỷ lệ xác minh; không dùng số trường/văn phòng làm mẫu số. Nếu không có quán, trả cả tử/mẫu và tỷ lệ null để Ánh xử lý, không gán tùy tiện 100%.
- [x] Phân biệt “không tìm thấy trong dữ liệu phủ đủ vùng” với “chưa tải nguồn”. A gần nhất trong vùng tải phải có cờ giới hạn phạm vi; không khẳng định đó là điểm gần nhất toàn bộ thực tế.
- [x] Tạo một hàm/truy vấn dùng chung hỗ trợ tập POI loại trừ theo ID/brand để Ánh kiểm chứng chuỗi mà không xóa POI thật và không phải tự viết lại công thức C.
- [x] Upsert chỉ tiêu đúng ô/kỳ/phiên bản; lưu nguồn tổng hợp và metadata. Tính theo đợt thống nhất, không để nửa số ô có kết quả mới và nửa còn lại giữ kết quả cũ khi lỗi.
- [x] Test điểm ở trong/ngoài 400 m, tại tâm, trên biên; một quán không bị nhân lên bởi JOIN với nhiều trường/đường; đường gần hơn tăng A; đối thủ gần hơn tăng C; null/zero; loại chuỗi chỉ ảnh hưởng tập đối thủ yêu cầu.
- [x] Test thống kê vùng không cộng trùng tỉnh/phường/VN; test dữ liệu ở mép phường vẫn nhận quán trong vùng đệm.

**Kết quả triển khai 15/12/2026:** `grid-indicators` đã có chế độ xem trước/ghi DB, phương pháp `grid-inputs-rank-min-v1`; hàm `compute` hỗ trợ loại OSM ID/thương hiệu, chỉ cho xem trước khi loại. Chạy trên DB riêng `vmm_t03_test`: 82 dòng thành phần và 328 chỉ tiêu; cả Q/A/C/D đều null, do OSM partial và D chưa thu thập. Có 70 ô đủ dân số nhưng chưa đủ điều kiện Q. Thành phần đếm được chỉ là tập đã có trong nguồn khi coverage thiếu. 107 test backend qua; chưa tính S, phân loại độ tin cậy hoặc tích hợp API lưới. Danh mục ngoài `amenity=cafe` còn chờ thống nhất; chưa đạt dữ liệu Q/A/C đầy đủ.

**Đạt khi:** Ánh nhận các chỉ số, thành phần, nguồn, phương pháp và metadata tin cậy; có kết quả fixture biết trước; rerun cho cùng đầu vào ra cùng kết quả. Chưa có dữ liệu thật vẫn bàn giao code/test, nhưng tách rõ trạng thái “pipeline xong” và “đã nạp thật”.

### 8. Chuẩn hóa thông tin khách hàng từ báo cáo công khai — P0, 4 giờ

**Thay đổi phạm vi ngày 15/12/2026:** thay pipeline nhập phiếu bằng dữ liệu thứ cấp. Không triển khai lệnh `survey`, không tạo phiếu tổng hợp trong DB thật. Đây không phải hoàn thành yêu cầu khảo sát tại địa bàn của báo cáo gốc.

**Phụ thuộc:** tài liệu trong `data/raw/market_reports/`. **Bàn giao:** cho Ánh/Tùng trước 21:00 ngày 2 theo mốc kế hoạch.

**File dự kiến:** `backend/pipelines/extract/market_reports.py`, `transform/market_insights.py`, `load/market_insights.py`, `run.py`; fixture và test mới của Tú.

- [x] Trích các chỉ tiêu có thể kiểm tra từ báo cáo; không tự suy con số từ nhận xét định tính hoặc tạo lại phiếu của từng người.
- [x] Chuẩn bị dữ liệu tổng hợp có cấu trúc: `source_id`, tên chỉ tiêu, giá trị/đơn vị, mẫu số nếu có, kỳ, phạm vi địa lý, nhóm đối tượng, cỡ mẫu nghiên cứu, phương pháp, trang và URL nguồn.
- [x] Lưu vào `market_insights` riêng; không ghi thống kê toàn quốc/Hà Nội vào `indicator_values` của một ô. Các báo cáo khác kỳ hoặc khác mẫu giữ bản ghi riêng, không cộng cỡ mẫu hay gộp tỷ lệ tùy tiện.
- [x] Kiểm tra Q&Me: chi tiêu mỗi khách/lượt không đồng nghĩa giá mỗi ly hoặc mức giá tối đa chấp nhận. Thiếu chỉ tiêu thì để thiếu.
- [x] Nhập lặp an toàn theo nguồn/phiên bản/chỉ tiêu/phân nhóm; lưu dữ liệu làm sạch trong `data/processed/`, giữ PDF gốc ở raw.
- [x] Bàn giao `d_raw=null`, `sample_size=0`, `insufficient_sample=true` cho toàn bộ ô; nguồn thị trường không tạo dữ liệu D. Khi lưu chỉ tiêu D null, nguồn và lý do phải ghi là chưa có dữ liệu, không ghi đã khảo sát.
- [x] Unit/integration test bản ghi tổng hợp, nguồn/trang, dữ liệu thiếu, nhập lặp và không rò thống kê ngoài địa bàn thành khảo sát địa phương.

**Kết quả triển khai 15/12/2026:** đã đối chiếu trực quan PDF Q&Me trang 2, 6, 9, 11 và 15, khóa catalog bằng SHA-256; CLI `market-reports` mặc định xem trước/rollback. Đã nạp thử/lặp 8 chỉ tiêu trên DB riêng `vmm_t03_test`; dân số, Q/A/C/D và số phiếu không thay đổi. Cỡ mẫu nghiên cứu 200 người lưu riêng, mẫu số chỉ tiêu để null khi nguồn không công bố rõ. 125 test backend qua. API tóm tắt khách hàng đã triển khai ở mục kế tiếp; tích hợp giao diện còn chờ Tùng.

**Đạt khi:** thống kê thứ cấp truy nguyên được và API phân biệt được tham khảo thị trường với khảo sát địa phương. Không có yêu cầu thu phiếu hay thư mục raw/survey.

## 5. Ngày 3 — API khách hàng, thương hiệu và triển khai (16/12, 11 giờ)

### 9. API thông tin khách hàng từ dữ liệu thứ cấp — P0, 1,5 giờ

**Phụ thuộc:** chuẩn hóa báo cáo khách hàng. Giữ endpoint `GET /api/v1/survey/summary?geo_code=` để tương thích hợp đồng tích hợp; `/survey/count` đang có vẫn là đếm vùng, không liên quan phiếu khảo sát. Hợp đồng/mẫu bàn giao theo mốc 10:00 ngày 1, API thật trước 11:00 ngày 3; khi đổi phạm vi phải gửi hợp đồng cập nhật cho Tùng trước tích hợp.

**File dự kiến:** `backend/app/api/v1/endpoints/survey.py`, `app/services/survey.py`, `app/schemas/survey.py`, `app/repositories/survey.py`; integration test mới của Tú. Frontend/client/mock thuộc Tùng.

- [x] Nhận mã phường hoặc cell_id tồn tại; mã sai trả 404.
- [x] Trả `sample_size=0`, `insufficient_sample=true`, `survey_status=not_collected`; các chỉ tiêu khảo sát địa phương trong needs/preferences/behavior là null kèm lý do.
- [x] Trả phần `reference_insights` riêng: chỉ tiêu, giá trị/đơn vị, phạm vi thực của nguồn, kỳ, cỡ mẫu nghiên cứu, phương pháp, nguồn/trang và giới hạn. Cỡ mẫu nguồn có tên riêng `study_sample_size`, không gán vào sample_size của địa bàn.
- [x] Dữ liệu tham khảo hiển thị như nhau ở các ô nếu dùng cùng báo cáo; ghi rõ không phải ước lượng riêng theo ô. Không trả lý do mua, tỷ lệ mua thường xuyên hay quãng đường đi bộ nếu tài liệu không đo.
- [x] Chuẩn bị mẫu đủ tham khảo/không có tham khảo/mã sai và hợp đồng trong README cho Tùng; chưa xác nhận Tùng tích hợp hoặc hiển thị giao diện.
- [x] Test sample_size luôn bằng 0, D không được suy từ nguồn, phạm vi/cỡ mẫu nguồn tách biệt và không làm hỏng survey/count.

**Kết quả triển khai 15/12/2026:** endpoint/service/schema/repository đã có; 135 test backend qua. Gọi thử app trên DB riêng `vmm_t03_test`: phường/ô trả 200 với 8 tham khảo, mã sai trả 404; mẫu chưa có nguồn được mô phỏng không xóa dữ liệu. Mọi mẫu giữ số phiếu 0, D null và các trường địa phương null. Hợp đồng công khai trong README, response đầy đủ trong data/processed/api-examples (bị ignore). Chưa tích hợp client/mock/giao diện của Tùng; chưa phải kiểm tra trên bản triển khai HTTPS.

**Đạt khi:** API công khai phản ánh đúng phạm vi thứ cấp; không đánh là đã khảo sát khách hàng Cầu Giấy.

### 10. Chuẩn hóa thương hiệu từ dữ liệu có sẵn — P0, 3 giờ

**Phụ thuộc:** giới hạn phạm vi Cầu Giấy và nạp dữ liệu, tag POI và các nguồn công khai truy nguyên được. **Bàn giao:** ID chuỗi và giới hạn nguồn cho Ánh trước 12:00 ngày 3. Không yêu cầu thực địa, CSV xác minh hoặc lệnh verify.

**File dự kiến:** `backend/pipelines/transform/brands.py`, loader POI hiện có, `run.py`; mapping nguồn và test mới của Tú.

- [x] Ưu tiên tag brand/brand:wikidata của OSM; giữ ID, giá trị gốc, nguồn và thời điểm dữ liệu.
- [x] Mapping tên chỉ khi có bằng chứng rõ; trường hợp mơ hồ để chưa xác định. Không coi quán cùng tên là cùng chuỗi.
- [x] Mọi quán chưa có bằng chứng kiểm tra giữ unverified; không tự ghi confirmed_open hay ngày xác minh từ ngày tải OSM.
- [x] Nhập lại OSM không mất ID hoặc metadata nguồn. Không bắt buộc thêm quán bằng quan sát thủ công.
- [x] Chuẩn bị tập ID thương hiệu và mức độ thiếu tag cho Ánh kiểm chứng chuỗi; chưa xác nhận Ánh chạy kiểm chứng. Nêu đây là kiểm tra nội bộ với lớp POI thứ cấp, không phải kiểm chứng thực địa độc lập.
- [x] Test tag có/không brand, tên trùng, mapping mơ hồ và nhập lại không đổi trạng thái xác minh.

**Kết quả triển khai 15/12/2026:** CLI `brands` và nạp tag trong `osm` đã có, phương pháp `osm-brand-tags-v1`. Nạp thử/lặp trên DB riêng: 22/141 cafe có nhận diện tag, 119 chưa nhận diện, 7 nhóm ứng viên; cả 596 POI giữ ID và bằng chứng xác minh. Báo cáo ID/nguồn trong data/processed/brands-report.json (bị ignore). Không dùng mapping từ tên thiếu bằng chứng; coverage vẫn partial. Đã chạy lại metadata grid-indicators, không thay chính sách null. 151 test backend qua; kiểm chứng chuỗi của Ánh và xác nhận hoạt động độc lập chưa thực hiện.

**Đạt khi:** thương hiệu truy nguyên được; các quán chưa kiểm tra vẫn unverified; giới hạn kiểm chứng ghi rõ. Không cần thư mục raw/verification.

### 11. Đo thời gian phản hồi — P0, 1 giờ

**Phụ thuộc để đo thật:** triển khai HTTPS và vận hành có bản triển khai, API tìm kiếm/vị trí của Ánh đã ghép. Có thể viết script trước, nhưng chạy cuối sau bản triển khai cuối.

**File dự kiến:** `backend/scripts/benchmark.py` theo worklog; dữ liệu đo thô trong `data/processed/benchmarks/`; kết quả gọn đã kiểm tra trong `docs/reports/benchmark-api.md`.

- [ ] Script nhận base URL, mã địa bàn/cell và tọa độ có thật trong bộ thí điểm; không hardcode mã fixture vào phép đo production.
- [ ] Đo ít nhất ba nhóm theo worklog: hồ sơ, tìm kiếm, phân tích vị trí. Nêu chính xác endpoint và payload; hồ sơ/phân tích vị trí phải trả đối tượng đúng, không chấp nhận 404 hoặc response rỗng để ghi là nhanh.
- [ ] Đề xuất mỗi endpoint 5 lượt làm nóng rồi 30 lượt tuần tự, timeout hữu hạn; log thời gian từng lượt, HTTP status, lỗi và số lượt thành công. Đây là phép đo độ trễ nhẹ, chưa phải kiểm thử tải đồng thời.
- [ ] Dùng đồng hồ đo khoảng thời gian phù hợp, quy đổi ms; trung vị và p95 chỉ từ lượt thành công, lỗi báo riêng. Ghi quy tắc percentile, đề xuất nearest-rank: vị trí `ceil(0.95 * n)` sau sắp tăng.
- [ ] Ghi bản code triển khai, ngày giờ Asia/Bangkok, dữ liệu/phiên bản, máy chạy client, đường đi qua frontend hay gọi backend nội bộ, số lượt. Không so trực tiếp hai kết quả khác đường mạng.
- [ ] Nếu frontend mới chỉ có proxy GET, bàn giao yêu cầu để Tùng thêm route POST cho phân tích vị trí theo API của Ánh trước khi đo luồng công khai; Tú không sửa frontend để chạy benchmark.
- [ ] Kiểm thử nhỏ cho tính trung vị/p95, xử lý lỗi/timeout bằng transport giả; chạy phép đo thật sau triển khai cuối và ghi số đo thực tế.

**Đạt khi:** có kết quả median/p95 cùng số lượt/lỗi và bối cảnh; không điền trước số ms hoặc tự đặt tiêu chuẩn tốc độ đạt khi nhóm chưa thống nhất ngân sách phản hồi.

### 12. Triển khai demo HTTPS và hướng dẫn vận hành — P0, 5 giờ

**Phụ thuộc:** quyền máy chủ/tên miền; dữ liệu các công việc từ chuẩn hóa mã và ranh giới hành chính đến chuẩn hóa thương hiệu; backend/frontend tích hợp của Ánh/Tùng. Chuẩn bị hạ tầng từ sớm, triển khai lần đầu với code buổi sáng; cập nhật lại sau đóng băng **17:00 ngày 3**. Mục tiêu link cuối **20:00 ngày 3** theo worklog.

**File dự kiến:** `docker-compose.prod.yml`, cấu hình reverse proxy (ví dụ `deploy/Caddyfile` nếu dùng Caddy), `docs/deployment.md`, `.env.production.example` chỉ tên biến/giá trị mẫu. Dùng hai Dockerfile sẵn có; khi cần thay đổi, Tú bàn giao yêu cầu để Ánh sửa `backend/Dockerfile` và Tùng sửa `frontend/Dockerfile`. Thư viện backend và lockfile thuộc Ánh.

- [ ] Xác nhận môi trường có sẵn và quyền sử dụng. Kế hoạch mặc định là một máy chủ chạy Docker Compose, PostgreSQL/PostGIS có volume bền vững; chưa chọn nhà cung cấp hoặc phát sinh chi phí.
- [ ] Tạo compose production **độc lập** để không vô tình kế thừa cổng DB, `--reload` và bind mount từ compose phát triển. Nếu dùng override, phải kiểm tra cấu hình đã hợp nhất và xác nhận các mục cũ thực sự bị bỏ.
- [ ] Build hai image từ đúng `backend/Dockerfile`, `frontend/Dockerfile`, dùng `uv.lock`; gắn tag phiên bản có thể quay lại. Kiểm tra image chạy trên máy sạch, có thư viện raster/PDF mà bản code cuối cần.
- [ ] Frontend truy cập backend qua mạng nội bộ; backend truy cập DB nội bộ. Chỉ reverse proxy công khai cổng web; không công khai 5433/5432 và backend quản trị.
- [ ] Cấu hình DNS và HTTPS, chuyển hướng HTTP; kiểm tra chuỗi chứng chỉ bằng trình duyệt ngoài máy chủ. Kiểm tra và cấu hình giới hạn token WeMap theo tên miền demo như worklog yêu cầu. Nếu tài khoản/dịch vụ không hỗ trợ, ghi rõ yêu cầu này còn vướng để nhóm xử lý, không đánh hoàn thành giới hạn tên miền chỉ vì token dùng được.
- [ ] Đặt bí mật runtime: `DATABASE_URL`, mật khẩu DB, `JWT_SECRET`, token WeMap; phối hợp Ánh/Tùng về cookie `HttpOnly`, `Secure`, SameSite và CSRF. Không đưa giá trị thật vào Git, ảnh, log hoặc manifest xuất bản.
- [ ] Tách healthcheck frontend, backend và DB; chờ DB sẵn sàng trước migration; chạy migration tuần tự trước khi nhận lưu lượng. Khi có nhiều instance, không để từng instance tự cạnh tranh chạy migration.
- [ ] Nạp dữ liệu thật từ các pipeline đã kiểm thử; chuyển artifact dữ liệu cần thiết vào volume/thư mục vận hành, không chép vào image. Kiểm tra nguồn, kỳ, số bản ghi, nhãn và không còn fixture/demo trong tập dùng nghiệm thu thật.
- [ ] Kiểm tra đường ghi tạm và dung lượng cho PDF; thời gian chờ reverse proxy phù hợp với endpoint xuất PDF. Phần sửa logic PDF vẫn thuộc Ánh.
- [ ] Chạy smoke test: mở trang, tìm Cầu Giấy, hồ sơ, dữ liệu lưới, phân tích vị trí, thống kê khách hàng. Ánh/Tùng phối hợp kiểm tra đăng nhập, quyền 401/404, lưu/mở dự án, PDF và các thao tác WeMap bằng token thật.
- [ ] Backup DB trước lần cập nhật cuối; giữ image cũ và runbook khôi phục. Khi migration không tương thích ngược, quay image đơn thuần không đủ; thử khôi phục backup trên DB riêng, không chạy downgrade phá dữ liệu production.
- [ ] Triển khai bản cuối sau 17:00, ghi tag/revision và chạy lại smoke test; sau đó chạy đo thời gian phản hồi. Mở link từ máy/trình duyệt ngoài môi trường phát triển.
- [ ] Runbook ghi lệnh build/start/migrate/load, cách xem log không lộ bí mật, backup/restore, cập nhật image và xử lý backend/WeMap lỗi; giao quyền vận hành theo kênh của nhóm.

**Đạt khi:** link HTTPS chạy trên máy chưa cài dự án; data volume tồn tại sau restart; đã kiểm tra bản cuối, biết cách phục hồi và có bằng chứng che bí mật. Chỉ có compose file hoặc image build được chưa đủ để đánh “đã triển khai”.

### 13. CI và bảo vệ nhánh — P0, 0,5 giờ

**Phụ thuộc:** quyền repo của chủ sở hữu; PR/code mới đã được nhóm push. Cấu hình CI hai job đang có; 0,5 giờ là kiểm tra/cấu hình, không gồm sửa lỗi test lớn.

**File dự kiến:** `.github/workflows/ci.yml` nếu cần, README badge/hướng dẫn; phần branch protection là cấu hình GitHub.

- [ ] Chạy lại ruff, format check, mypy và pytest của backend; các thay đổi `api_client`/mock chạy thêm frontend unit. Thay đổi schema phải chạy integration với PostGIS thật trên DB test.
- [ ] CI không phụ thuộc tải OSM/WorldPop hay token WeMap trực tiếp; test pipeline dùng fixture nhỏ tổng hợp. Integration/e2e frontend dùng backend thật trên DB test như cấu hình hiện có.
- [ ] Cập nhật fixture một cách có kiểm soát: ưu tiên fixture riêng cho test mới; nếu sửa fixture chung thì Tú cập nhật test thuộc phần mình và bàn giao thay đổi số đếm cho Ánh/Tùng sửa test của họ. Test frontend/integration/e2e thuộc Tùng; Tú không sửa các file đó.
- [ ] Kiểm tra **run thực tế trên GitHub** của commit/PR cần nghiệm thu. File YAML tồn tại hoặc badge có mặt không chứng minh CI đã xanh.
- [ ] Chủ repo bật branch protection/ruleset cho `main`: PR, ít nhất một lượt duyệt và required checks theo tên job thực tế. Kiểm tra quyền bypass và tính năng sẵn có của repo trước khi ghi đã bật.
- [ ] Ánh duyệt phần của Tú; Tú review PR của Ánh theo phân công, chú ý migration 0003, cách đọc chỉ số và quyền dự án. Không đánh thay trạng thái review khi chưa review.

**Đạt khi:** có link CI run xanh đúng revision và bằng chứng cấu hình bảo vệ nhánh. Việc push, tạo/gộp PR và thay đổi settings được người có quyền thực hiện; kế hoạch này không tự thực hiện chúng.

## 6. Thứ tự thực hiện và mốc phối hợp

### 6.1. Luồng phụ thuộc

```text
Chốt dữ liệu và hợp đồng schema
  → Tạo migration
  → Chuẩn hóa ranh giới, mã và quan hệ cha
      → Khóa phạm vi Cầu Giấy và nạp OSM/WorldPop
      → Dựng lưới 250 m
      → Nạp dân số tỉnh và tổng cả nước
  → Nạp đường chính

Phạm vi + lưới + đường → Tính Q/A/C
  → Ánh: chuẩn hóa chỉ số, tính S, API lưới và vị trí

Báo cáo công khai → Chuẩn hóa thông tin khách hàng → API khách hàng
  → Tùng: hiển thị hồ sơ
D thiếu dữ liệu → Ánh: chốt chính sách xử lý

Phạm vi + tag OSM → Chuẩn hóa thương hiệu
  → Ánh: kiểm chứng nội bộ trong giới hạn nguồn

Chuẩn bị triển khai sớm → Bản tích hợp cuối → HTTPS → Đo độ trễ
CI chạy theo từng PR và kiểm tra lại trên bản triển khai cuối
```

Các nhánh trong sơ đồ là phụ thuộc kỹ thuật, không có nghĩa Tú làm nhiều việc cùng lúc. Có thể chuẩn bị schema/mock/script trước khi dữ liệu thật đến để giảm chờ.

### 6.2. Phân bổ giờ để không trễ đầu vào người khác

- **14/12:** chốt và bàn giao hợp đồng API vùng, API khách hàng cùng response mẫu đủ/thiếu/rỗng cho Tùng **trước 10:00**; chốt hợp đồng chỉ số thô cho Ánh. Tùng viết client/mock từ hợp đồng, không chờ API thật. Bắt đầu chuẩn bị schema và hợp đồng dữ liệu; chuẩn hóa mã và ranh giới hành chính trước lần nạp chính thức giới hạn phạm vi Cầu Giấy và nạp dữ liệu; sau đó dựng lưới 250 m và dân số theo ô và nạp đường chính OSM. Tổng 12,5 giờ công theo worklog. Migration 0002 có mốc merge trước 12:00; ranh giới và lưới trước 21:00. Nếu bắt đầu muộn, báo mốc mới cho nhóm; không giữ giờ cũ trên giấy.
- **15/12:** nạp dân số tỉnh và API vùng (2 giờ), API vùng (1,5 giờ), tính Q/A/C và độ tin cậy (5 giờ), chuẩn hóa báo cáo khách hàng (4 giờ) cộng **12,5 giờ**. Nếu làm tuần tự từ 07:00 thì API vùng xong 10:30 nhưng Q/A/C chỉ xong 15:30, trễ mốc 14:00; chuẩn hóa báo cáo khách hàng chỉ xong 19:30 khi không có chờ đợi hay lỗi. Muốn giao Q/A/C lúc 14:00 cần bắt đầu trước 05:30 hoặc chuyển chuẩn bị/tính toán sang ngày 1 sau khi có lưới. Không giữ đồng thời mốc 11:00, 14:00 và 21:00 như cam kết chắc chắn khi đầu vào chưa đủ.
- **16/12 buổi sáng:** API thông tin khách hàng và chuẩn hóa thương hiệu dùng 4,5 giờ; bắt đầu khoảng 07:00 thì có thể bàn giao API khách hàng trước 11:00 và dữ liệu thương hiệu trước 12:00 khi không phát sinh lỗi lớn. Hợp đồng và response mẫu phải được bàn giao trước 10:00 ngày 1; client/mock do Tùng thực hiện.
- **16/12 sau bàn giao dữ liệu:** triển khai HTTPS và vận hành chia khoảng 4 giờ chuẩn bị/triển khai trước đóng băng và 1 giờ cập nhật/kiểm tra sau 17:00; CI và bảo vệ nhánh 0,5 giờ; đo thời gian phản hồi 1 giờ sau bản cuối. Các mốc này phụ thuộc hạ tầng đã sẵn sàng; không dồn việc xin máy chủ/DNS vào buổi chiều cuối.

**Điểm không có dự phòng:** 36 giờ là khối lượng lớn cho một người trong ba ngày. Các phần bổ sung để bảo toàn dữ liệu, sửa truy vấn nhiều cấp và chốt công thức chưa được lượng hóa riêng trong worklog. Sau chuẩn bị schema và hợp đồng dữ liệu và cuối ngày 1 phải ước lượng lại phần còn lại, ghi rõ việc nào vượt và ảnh hưởng tới ai.

### 6.3. Gói bàn giao cho từng người

**Cho Ánh:** schema/khóa và migration chain; fixture lưới; trường Q/A/C/D và đơn vị; giá trị null/zero; phạm vi 400/800 m; phiên bản công thức, nguồn và độ phủ; số phiếu, tỷ lệ xác minh và ngày nguồn; tập ID chuỗi để loại trừ. Ánh phản hồi bằng test consumer đọc đúng dữ liệu, không chỉ xác nhận tên field.

**Cho Tùng:** hợp đồng API vùng và `/survey/summary` cùng response mẫu trước 10:00 ngày 1; mẫu GeoJSON, mã thật, quan hệ cha, nhãn cấp dữ liệu và kỳ dân số khi có dữ liệu. Mẫu phải thể hiện đủ mẫu/thiếu mẫu/chưa phủ dữ liệu. Client/mock, route giao diện, template và map do Tùng viết.

**Cho cả nhóm:** cách chạy lại pipeline, số bản ghi đã đối soát, dữ liệu còn thiếu, đường dẫn demo, revision deploy, kết quả benchmark và bằng chứng CI. Kế hoạch không tự gửi email/chat tới thành viên.

## 7. Kiểm thử, bằng chứng và cập nhật tiến độ

### 7.1. Kiểm tra sau mỗi phần code

- Chạy ruff lint và `ruff format --check`, mypy cho ứng dụng đã thay đổi.
- Chạy unit/integration liên quan. Migration, tính khoảng cách, vùng biên, dân số không trùng cấp và thống kê ô phải có test với PostGIS thật.
- Test tính năng mới đặt trong file test mới của Tú; chỉ sửa fixture chung, `backend/tests/seed.py`, `backend/tests/conftest.py` và file cũ `backend/tests/integration/test_api.py` theo vùng được worklog giao. Thay đổi test của Ánh/Tùng phải bàn giao cho người phụ trách.
- Kiểm thử lỗi dữ liệu: nhập lại, rollback khi nạp lỗi, dữ liệu thiếu, sai mã/kỳ/CRS, không có nguồn và không mất thông tin xác minh khi tải lại.
- Frontend client/mock thay đổi thì chạy frontend unit; nếu thay đổi luồng UI cùng Tùng, chạy integration/e2e với backend thật. Test không có token không được dùng làm bằng chứng WeMap đã chạy.
- **DB test riêng:** `tests.seed` hiện downgrade về base rồi nạp lại; xác minh đúng DB test trước khi chạy. Không chạy reset test trên DB phát triển/production có dữ liệu thật.

Ví dụ lệnh từ thư mục gốc, khi container đã chạy và DB `vmm_test` riêng đã được tạo:

```powershell
docker compose exec backend ruff check .
docker compose exec backend ruff format --check .
docker compose exec backend mypy
docker compose exec backend pytest tests/unit
docker compose exec -e TEST_DATABASE_URL=postgresql://vmm:vmm@db:5432/vmm_test backend pytest
docker compose exec frontend ruff check .
docker compose exec frontend ruff format --check .
docker compose exec frontend mypy
docker compose exec frontend pytest -m "not backend"
```

CLI đã có `admin`, `grid`, `grid-indicators`, `province-template`, `province-population`, `osm`, `worldpop`, `population-template`, `population`, `seed-demo`. CLI `market-reports` đã có, đọc catalog trích thủ công và kiểm tra checksum PDF trước khi nhập.

### 7.2. Bằng chứng tối thiểu mỗi lần bàn giao

- Revision code/migration, lệnh chạy, thời điểm và phạm vi dữ liệu.
- Đầu vào: manifest nguồn, kỳ/địa giới/checksum, loại dữ liệu thật hay tổng hợp.
- Số bản ghi đọc/hợp lệ/bỏ qua/cập nhật; lỗi chưa giải quyết; độ phủ và giới hạn.
- Kết quả test; ảnh/API response cần thiết, đã che bí mật và không chứa từng phiếu khảo sát.
- Dữ liệu thô/processed để trong thư mục bị ignore; chỉ commit fixture tổng hợp nhỏ và kết quả tổng hợp đủ dùng cho báo cáo. Không đính kèm bản nháp báo cáo riêng vào Git.

### 7.3. Cách cập nhật các tài liệu hiện có

- các công việc từ chuẩn bị schema và hợp đồng dữ liệu đến nạp dân số tỉnh và API vùng bàn giao bằng chứng cho Ánh cập nhật PLAN 3.1, 3.3, 3.6, 4.1 và các dòng dữ liệu tương ứng trong mapping.
- các công việc từ tính Q/A/C và độ tin cậy đến chuẩn hóa báo cáo khách hàng bàn giao bằng chứng cho Ánh cập nhật PLAN 4.1, 4.9; chỉ đánh phần dữ liệu của Tú, không đánh thay mô hình S/độ tin cậy của Ánh hoặc giao diện của Tùng.
- các công việc từ API thông tin khách hàng đến chuẩn hóa thương hiệu bàn giao bằng chứng về lớp khách hàng, phần thông tin thứ cấp/thương hiệu; kiểm chứng chuỗi chỉ hoàn thành khi Ánh đã chạy và có kết quả thật.
- các công việc từ đo thời gian phản hồi đến CI và bảo vệ nhánh bàn giao bằng chứng cho Ánh cập nhật PLAN 4.10, 5.6 và trạng thái CI/triển khai trong mapping.
- Ghi ngày cập nhật, đường dẫn code/test và bằng chứng; chỉ đánh ✅ khi code có và test liên quan qua. “Đã viết pipeline”, “đã nạp dữ liệu thật”, “đã kiểm tra trên giao diện” là ba bằng chứng khác nhau.
- Điền hàng theo dõi của Tú trong worklog theo việc thực tế/PR đã merge; không ghi PR hoặc kết quả chưa tồn tại.

## 8. Rủi ro, P1 và phương án khi trễ

- **Nguồn hành chính/giấy phép chưa xong:** tiếp tục parser/test và chuẩn bị bộ minh họa có quyền dùng; ghi chưa đạt dữ liệu thật. Không tự thay mã chính thức bằng mã đoán.
- **Overpass chậm:** tái sử dụng snapshot đã ghi nguồn và thời điểm, thu hẹp truy vấn theo phạm vi có đệm; không chạy retry vô hạn. Không đánh độ phủ đầy đủ nếu tải dở.
- **Không khảo sát/thực địa theo phạm vi mới:** D luôn null, API ghi chưa thu thập, quán chưa kiểm tra giữ unverified. Báo cáo thị trường hiển thị riêng; kiểm chứng chuỗi ghi giới hạn dữ liệu thứ cấp.
- **Cần hiệu chỉnh Q/A/C:** công thức mặc định đã ghi ở mục 2.4 là giả thuyết thiết kế. Bàn giao cả thành phần và test không gian để Ánh/nhóm có thể đổi `method_version` sau kiểm chứng mà không phải thu thập lại dữ liệu nguồn.
- **Ánh/Tùng chưa có API/UI cuối:** tích hợp qua schema/mock đã thống nhất; ghi lỗi hợp đồng cụ thể, tránh mỗi người tự đổi tên field.
- **Chưa có hạ tầng/quyền repo:** giao cấu hình/runbook và phần test làm được; trạng thái link demo/CI thực tế/branch protection vẫn để chưa hoàn thành.
- **Chậm P0:** bỏ nhận P1; áp dụng các mức cắt giảm trong worklog sau khi nhóm thống nhất và cập nhật báo cáo. Chỉ các phần của Tú bị ảnh hưởng trực tiếp mới điều chỉnh ở đây; không tự bỏ WeRouting, PDF hoặc lưu so sánh của người khác.

### P1.1. API tuyến giao thông — 0,5 giờ

**Phụ thuộc:** nạp đường chính OSM đã nạp đường; chỉ làm sau toàn bộ P0. Tú phụ trách backend, Tùng phụ trách lớp `line` và ô bật/tắt.

- [ ] Viết `GET /api/v1/roads` trả GeoJSON trục đường với ID, loại đường, tên và nguồn; kiểm thử geometry và tập rỗng.
- [ ] Giao schema và response mẫu để Tùng viết client/mock và lớp bản đồ.
- [ ] Endpoint `roads` là phần P1 được worklog giao riêng cho Tú. Nếu cần đăng ký router mới, bàn giao để Ánh sửa `backend/app/api/v1/router.py`; Tú không tự sửa router chung.

**Đạt khi:** API trả dữ liệu đường đã nạp và Tùng có hợp đồng để hiển thị. Thời gian sửa router chung/giao diện thuộc người phụ trách tương ứng.

### P1.2. Metadata từng chỉ tiêu trong hồ sơ vùng — 1,5 giờ

**Phụ thuộc:** nạp dân số tỉnh và API vùng; chỉ làm sau P0. Phần P0 vẫn phải có `level` và nguồn/kỳ cần thiết theo hợp đồng; P1 hoàn thiện metadata của từng chỉ tiêu và cảnh báo trộn dữ liệu.

- [ ] Bổ sung năm/kỳ, đơn vị và nguồn cho từng chỉ tiêu của `GET /api/v1/regions/{geo_code}/profile`.
- [ ] Trả cờ và mô tả khi các chỉ tiêu trong hồ sơ khác năm hoặc khác cấp; không suy dữ liệu cấp tỉnh thành dữ liệu cấp phường.
- [ ] Kiểm thử metadata khớp bản ghi nguồn, chỉ tiêu thiếu dữ liệu và cờ trộn năm/cấp; giao response mẫu cho Tùng hiển thị.

**Đạt khi:** từng chỉ tiêu truy ngược được kỳ/đơn vị/nguồn, cảnh báo phản ánh đúng tập dữ liệu trả về.

### P1.3. Bộ lọc năm và nguồn cho regions — 1 giờ

**Phụ thuộc:** nạp dân số tỉnh và API vùng và hợp đồng metadata; chỉ làm sau P0. Tú viết backend, Tùng viết bộ lọc và cảnh báo trên giao diện.

- [ ] Thêm tham số `year`, `source` cho API `regions`; chốt quy tắc áp dụng cho danh sách/hồ sơ với Tùng, giữ hành vi hiện tại khi không truyền bộ lọc.
- [ ] Lọc đúng năm và nguồn, không âm thầm lấy số liệu khác kỳ/nguồn để lấp chỗ trống; trả rõ trường hợp không có dữ liệu phù hợp.
- [ ] Viết test bộ lọc riêng lẻ/kết hợp, giá trị không hợp lệ và kết quả rỗng; giao hợp đồng, response mẫu để Tùng nối giao diện.

**Đạt khi:** phản hồi khớp bộ lọc và vẫn giữ metadata/cờ trộn dữ liệu cần thiết.

Ba việc P1 trên đã giao cho Tú trong worklog, tổng **3 giờ ngoài 36 giờ P0**. Reverse geocoding thuộc Tùng; API giả thuyết cho luồng bốn bước thuộc Ánh, giao diện luồng đó thuộc Tùng. Nếu không làm P1, Tú bàn giao trạng thái để nhóm ghi vào phần Hạn chế của báo cáo.

## 9. Checklist kết thúc phần của Tú

- [x] chuẩn bị schema và hợp đồng dữ liệu phần code: migration nâng/hạ/nâng lại qua trên DB test; hợp đồng dữ liệu đã viết. Ánh chưa review/merge hoặc xác nhận tích hợp 0003.
- [ ] giới hạn phạm vi Cầu Giấy và nạp dữ liệu: đúng phường, vùng đệm đủ, nạp lại không mất dữ liệu đã xác minh.
- [ ] chuẩn hóa mã và ranh giới hành chính: mã/cha/hiệu lực/nguồn đúng; thêm cấp hành chính không gây cộng trùng.
- [ ] dựng lưới 250 m và dân số theo ô: ô 250 m có ID ổn định, phần biên và tổng dân số kiểm tra được.
- [ ] nạp đường chính OSM: đường có geometry thật, nguồn và độ phủ phục vụ A.
- [ ] nạp dân số tỉnh và API vùng: dân số cùng kỳ/địa giới, tổng VN chỉ lập khi đủ điều kiện; API vùng lọc đúng cấp/cha, hồ sơ tỉnh/VN có `level` của từng chỉ tiêu.
- [ ] tính Q/A/C và độ tin cậy: code/thành phần giải thích đã qua test, có phiên bản phương pháp; chưa đủ độ phủ dữ liệu thật và chưa bàn giao tích hợp với Ánh.
- [x] chuẩn hóa báo cáo khách hàng phần dữ liệu: 8 chỉ tiêu thứ cấp có nguồn/trang/phạm vi/kỳ, nạp thử/lặp qua trên DB riêng; D null, số phiếu nhóm bằng 0; API tóm tắt đã có ở công việc kế tiếp; giao diện còn chờ tích hợp.
- [x] API thông tin khách hàng phần backend: API và mẫu response đã chuẩn bị cho Tùng; khảo sát địa phương thiếu, reference_insights và study_sample_size tách biệt. Giao diện/chạy tích hợp với Tùng còn mở.
- [x] chuẩn hóa thương hiệu phần dữ liệu: brand/nguồn bảo toàn, quán chưa kiểm tra giữ unverified; đã chuẩn bị tập ID/giới hạn cho Ánh. Script kiểm chứng của Ánh còn mở.
- [ ] đo thời gian phản hồi: median/p95 và lỗi được đo trên bản triển khai cuối, bối cảnh đầy đủ.
- [ ] triển khai HTTPS và vận hành: link HTTPS kiểm tra từ máy ngoài, dữ liệu thật và phương án phục hồi đã kiểm tra.
- [ ] CI và bảo vệ nhánh: CI thực tế xanh, branch protection được xác nhận bởi người có quyền.
- [ ] Hợp đồng API vùng/khách hàng và response mẫu bàn giao trước 10:00 ngày 1; API thật bàn giao theo mốc riêng trong worklog.
- [ ] P1.1 (chỉ sau P0): API roads xong hoặc ghi chưa làm.
- [ ] P1.2 (chỉ sau P0): metadata/cờ trộn năm/cấp xong hoặc ghi chưa làm.
- [ ] P1.3 (chỉ sau P0): bộ lọc year/source xong hoặc ghi chưa làm.
- [ ] Tú ghi trạng thái phần mình trong worklog và tài liệu nguồn; Ánh cập nhật PLAN/mapping theo bằng chứng Tú bàn giao.

Hoàn thành tài liệu kế hoạch này không tự đánh hoàn thành bất kỳ tính năng, lần nạp dữ liệu hay tiêu chí nghiệm thu nào ở trên.
