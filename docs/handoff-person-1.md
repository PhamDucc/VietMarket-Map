# VietMarket Map Hà Nội · Bàn giao người 1

## Bản Anh/96–103

Mã nằm trên [nhánh main](https://github.com/PhamDucc/VietMarket-Map/tree/main). Dùng [bản đồ](http://localhost:8080/) để tra doanh nghiệp và [bảng phân tích](http://localhost:8080/studio) để so sánh thị trường. Khi không cấu hình khóa frontend, danh sách và tọa độ vẫn dùng được. Chỉ mở nền bản đồ WeMap với token khi được phép sử dụng quota. Giữ phần gọi WeMap từ backend ở chế độ tắt. Các lớp mới đọc dữ liệu đã nạp cục bộ.

### 1. Cài đặt và kiểm chứng

1. Sao lưu dữ liệu đang dùng. Cập nhật mã từ main. Giải nén một gói nội bộ ngay tại gốc dự án để có thư mục `data/`. Dùng `VietMarket_Map_Ha_Noi_Anh96-103.zip` cho bản mới. Nếu đã có đúng bản Anh/84–95 với 19.470 hồ sơ, chỉ cần `Cap_nhat_Ha_Noi_Anh96-103.zip`. Gói nhỏ thay ba tệp lớp bản đồ và giữ nguyên danh bạ. Kiểm tra `SHA256SUMS.txt` trước khi nạp. Không đưa gói, danh bạ, khóa hay tệp môi trường lên Git.
2. Chạy `docker compose up -d --build` và `docker compose exec backend alembic upgrade head`. Migration 0011 thêm bảng riêng cho chỉ dẫn và tự xóa chỉ dẫn khi hồ sơ nguồn thay đổi tên, mã, địa chỉ chuẩn hóa hoặc trạng thái duyệt.
3. Khi cài mới, làm theo [quy trình nạp Hà Nội](https://github.com/PhamDucc/VietMarket-Map/blob/main/docs/research-hanoi.md) để nạp địa giới, dân số, OSM, danh bạ và lớp đã duyệt từ gói. Bỏ qua các bước thu thập trực tuyến. Sau đó chạy theo thứ tự dưới đây cho cả hai trường hợp.

```sh
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_map.jsonl.gz --apply
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_extension.jsonl.gz --extension --apply
docker compose exec backend python -m pipelines.company_guides /data/exports/hanoi/company_guides.jsonl.gz --apply
docker compose exec backend python -m tests.accept_hanoi
```

Nếu trình nạp báo sai danh bạ, kiểm tra phiên bản và các thay đổi đã duyệt tại máy. Nạp thử tệp chỉ dẫn bằng cách bỏ `--apply`. Đối chiếu dữ liệu trước khi ghi thay thế.

### 2. Lớp doanh nghiệp trên bản đồ

Trong **Doanh nghiệp Hà Nội**, bật từng nhóm. Tìm theo tên, mã hồ sơ hoặc địa chỉ trong các lớp đang bật. Mở **Danh sách và tọa độ** khi chưa có bản đồ nền. Các hồ sơ trùng tọa độ dùng chung một điểm với màu của lớp ưu tiên cao nhất. Bấm điểm để xem từng hồ sơ và loại bằng chứng.

| Phạm vi truy vấn địa chỉ | Hồ sơ | Vị trí phân biệt |
|---|---:|---:|
| V, A, B mặc định của API | 1.825 | 637 |
| V, A, B, C, I | 2.837 | 1.193 |
| V, A, B, C, I, E | 3.340 | 1.527 |

- **V** gồm 51 hồ sơ đã duyệt. **A** gồm 1.327 khớp OSM mạnh. **B** gồm 447 và **C** gồm 552 điểm tham khảo. **I** gồm 460 và **E** gồm 503 điểm ước tính. Mọi lớp ngoài V đều chưa được xác minh. Không dùng số điểm như số cửa hàng độc lập.
- Lấy đủ sáu lớp bằng `GET /api/v1/companies/map?tier=V&tier=A&tier=B&tier=C&tier=I&tier=E&limit=500&offset=0`. Đối chiếu tổng bằng `GET /api/v1/companies/map/coverage?include_extended=true`. Phân trang tới khi `has_more=false`. Tọa độ GeoJSON theo thứ tự kinh độ, vĩ độ.
- So với Anh/95, thêm 17 hồ sơ tại 9 phường, tăng ròng 6 vị trí. Có 13 tham chiếu cùng đường bao tòa nhà, 1 số nhà ngõ được phân biệt bằng địa bàn, 2 nội suy cùng địa chỉ trong ngõ và 1 địa chỉ trùng bản ghi đã ước tính. Giữ nguyên 3.323 điểm hồ sơ trước đó. Còn 15.437 hồ sơ có địa chỉ chờ đối chiếu, 691 thiếu địa chỉ và 2 bị che do trùng mã cùng địa chỉ với hồ sơ đã duyệt.
- Tệp `bao_cao/Ho_so_co_toa_do_Ha_Noi_3340.csv` chứa toàn bộ điểm địa chỉ. `bao_cao/Bo_sung_OSM_Ha_Noi_17.csv` chứa phần tăng. Khi mở CSV, đặt mã địa bàn và mã số doanh nghiệp thành văn bản để giữ số 0 đầu.

#### Chỉ dẫn ngõ và ứng viên cần kiểm tra

| Lớp | Hồ sơ khi bật tất cả tùy chọn | Vị trí | Cách đọc |
|---|---:|---:|---|
| F | 367 | 300 | Điểm giữa dọc ngõ dài tối đa 100 m, có lối vào và tuyến đầy đủ. Vẽ thêm đường từ `properties.route`. |
| G | 1.582 | 1.100 | Giao điểm với tuyến cha. Dùng để tiếp cận ngõ. |
| Q | 15 | 12 | Có bằng chứng nhưng cần duyệt. Ẩn mặc định. |

Các lớp có thể trùng hồ sơ. Mặc định `GET /api/v1/companies/guides` lấy F, G và loại ngách suy đoán, trả 1.429 hồ sơ sau khi loại trùng. Bật toàn bộ cho 1.584 hồ sơ khác với nhóm 3.340 điểm địa chỉ. Có 1.964 đối tượng và 1.412 vị trí chỉ dẫn. Đếm theo `site_id` hoặc đọc `distinct_sites`. Không cộng F/G/Q vào độ phủ địa chỉ, thống kê đối thủ hoặc chấm điểm mặt bằng.

```http
GET /api/v1/companies/guides?tier=F&tier=G&tier=Q&include_recovered=true&limit=500&offset=0
GET /api/v1/companies/guides/coverage?tier=F&tier=G&tier=Q&include_recovered=true
```

- Cả hai nhận `ward`, `bbox` theo điểm và `q`. Lặp tham số `tier`. Giữ `verified=false`, `is_address=false`, `requires_confirmation=true`. Thêm chú thích khi `recovered=true`. Số `footprints` là số đường bao nhà gần tuyến, không chứng minh số nhà.
- Trong 1.718 hồ sơ khớp tuyến ở Anh/95, 10 đã có điểm. Trong 1.708 hồ sơ còn lại, 1.363 có chỉ dẫn. Nhóm 178 ngách suy đoán trước đây có 148 hồ sơ có chỉ dẫn. Xử lý thêm tiền tố tầng và tổ dân phố đem lại 73 hồ sơ chỉ dẫn khác. Đối chiếu `bao_cao/Chi_dan_ngo_Ha_Noi_1584_ho_so.csv` theo cặp mã hồ sơ và lớp. `lane_audit.csv` là bảng gốc của Anh/95.
- Đã thử giấu 398 số nhà OSM. Phương pháp cũ dự đoán được 110, trong đó 1 sai hơn 50 m. Nhóm chỉ dành cho kiểm tra có 19 dự đoán, 4 sai hơn 50 m, sai lớn nhất 286,3 m. Chỉ 2 dự đoán mới đủ mốc đối chứng. Cỡ mẫu này chưa đủ để suy rộng độ chính xác. Xem `bao_cao/Kiem_dinh_ngo_Ha_Noi_Anh103.json`.
- Chạy `python tests/accept_guides.py http://localhost:8080` trong thư mục frontend đã cài Playwright và Chromium. Bài thử dùng bộ mô phỏng bản đồ, chặn truy cập bên ngoài, kiểm tra bộ lọc, tải lại kiểu bản đồ, tìm kiếm và danh sách. Chưa thử với SDK trực tuyến.

#### Tái tạo dữ liệu nếu cần

Dùng bản sao riêng của **gói Anh/84–95** và PBF Hà Nội cùng kỳ. Cài môi trường Python của dự án có Shapely và osmium. Chạy từ gốc kho mã, chọn đường dẫn đầu ra chưa tồn tại. Các bước này không cần thiết để chạy giao diện.

```sh
cd backend
python -m pipelines.hanoi_footprints ../../vn-hanoi.osm.pbf ../data/raw/vn_34.geojson ../../buildings.gz
cd ..
python tools/business/navigation_export.py data/exports/hanoi data/raw ../buildings.gz ../audit-103
```

### 3. Bảy dịch vụ nghiên cứu thị trường

Mọi đường dẫn API trong bảng có tiền tố `/api/v1/studio`. Frontend đi qua proxy cùng nguồn. Chọn nhóm ngành trước, dùng mã xã/phường 5 chữ số dạng chuỗi để giữ số 0 đầu.

| Dịch vụ | Cách dùng và dữ liệu |
|---|---|
| Bảng điều khiển | `POST /dashboard` với `{"category":"cafe"}`. Tổng hợp 126 địa bàn, 8.807.523 dân và 14.723 POI thuộc đúng một vùng. 6 POI ngoài vùng không được tính. |
| Cạnh tranh | Chọn tối thiểu hai thanh hoặc tên phường trong Tổng quan. So sánh POI cùng ngành theo số tuyệt đối, mỗi 10.000 dân và mỗi km². Số ít có thể phản ánh thiếu dữ liệu. |
| Nhu cầu và giá | Chọn địa bàn để xem POI bổ trợ và giả thuyết về nhóm khách. Chỉ số 0–100 dùng 60% dân số, 40% POI bổ trợ, mỗi biến chia cho cực đại toàn thành phố. Khi có đơn, cột riêng dùng 70% chỉ số nền và 30% số đơn chuẩn hóa cùng tháng. Cần hai địa bàn đủ dữ liệu và có ít nhất một đơn. Thiếu POI để trống điểm. Không suy ra doanh thu hay mức sẵn lòng trả. Giá chỉ có mẫu thực đơn cà phê. |
| So sánh mặt bằng | `POST /sites` nhận `category`, `radius` từ 100 đến 3.000 m và 2–8 phần tử `sites` gồm `name`, `lng`, `lat`. Dân số ước lượng theo diện tích giao. Lưu, mở lại và xóa phương án trên trình duyệt. |
| Xác thực địa chỉ | `GET /verification?budget=0&limit=20&offset=0&q=`. Ưu tiên ngõ nội thành, gom địa chỉ trùng, tách trường hợp đã có bằng chứng cục bộ. Khoảng 0–30 chỉ dùng để mô phỏng số lượt, không truy vấn quota thật. Bộ lọc q áp dụng cho danh bạ, hàng đợi tính toàn thành phố. |
| Cảnh báo địa điểm | Chọn địa bàn, vào Theo dõi, lưu mốc so sánh. Phát hiện mã POI mới kể cả khi số lượng không đổi và thay đổi dân số hoặc dữ liệu POI. Kiểm tra khi mở trang, đổi ngành, cập nhật hoặc mỗi 5 phút lúc trang hiển thị cho ngành đang chọn. Lưu tối đa 100 sự kiện cục bộ. Không gửi email, không chạy nền khi đóng trang. |
| Báo cáo | `POST /report` nhận `format` là `pdf` hoặc `xlsx`, `study` như dashboard, `wards` là các mã đã chọn, tùy chọn `comparison` như trên. Để trống danh sách mã để lấy toàn thành phố. Nhận tệp nhị phân. |

Ví dụ cấu trúc giao dịch tổng hợp để kiểm thử. Đây là dữ liệu minh họa, không lưu vào danh bạ hoặc cơ sở dữ liệu. Nhập tổng theo tháng và cùng kênh, cùng nhóm ngành. Đổi ngành sẽ xóa mẫu đang nhập.

```json
{"category":"cafe","period":"2025-01","transactions":[{"ward":"00004","orders":0},{"ward":"00008","orders":25}]}
```

Danh bạ trong Studio có thêm 80 ngành công khai, trong đó 79 hồ sơ có mã đăng ký dùng được. Chỉ ghép khi đúng mã hồ sơ, tên, địa chỉ và URL. `public_detail` đến từ tệp bổ sung, `registration` dựa trên hồ sơ cùng mã, `name_keyword` chỉ là gợi ý theo tên. Không thay đổi trường gốc trong các API cũ. Nhãn chi nhánh, văn phòng đại diện, điểm kinh doanh và trụ sở phụ thuộc cụm từ tường minh. Dùng `registered_address` cho các trường hợp còn lại.

### 4. Kiểm tra nhanh trước khi demo

- Khi đã có Playwright và Chrome, chạy từ `frontend` bằng `uv run python -m tests.accept_studio --channel chrome` để kiểm tra cả bảy dịch vụ trên bản cài Hà Nội. Trình duyệt kiểm thử chặn các yêu cầu bên ngoài máy.
- Mở `/studio`, chọn Cà phê và kiểm tra 1.561 POI cùng ngành. Chọn hai phường, đổi thước đo trên biểu đồ và mở bảng so sánh.
- Tạo phương án hai mặt bằng, mở lại sau khi tải lại trang, chạy so sánh rồi xuất cả hai định dạng. Đảm bảo PDF đọc được dấu tiếng Việt và Excel giữ số 0 đầu của mã.
- Theo dõi hai địa bàn. Cập nhật cùng dữ liệu không được phát cảnh báo trùng. Thay đổi ngành không được so với mốc ngành khác.
- Thử ngân sách 0 và 4. Trường `calls` luôn bằng 0. Giao dịch, phương án và theo dõi không cần phiếu khảo sát.

## Hướng dẫn bản đồ và các chức năng đã có

Thông tin cài đặt và số liệu mới ở trên được ưu tiên hơn các mốc lịch sử. Các đường dẫn trong các phần tiếp theo dùng tiền tố `/api/v1`.

### 1. Địa bàn và danh bạ

1. Mở Hà Nội bằng `GET /regions?level=xa_phuong&parent=01`. Tách viền thành phố khỏi lớp tô màu cấp xã. Dùng `/roads` và `/companies/map` theo `bbox` khi thu phóng, phân trang bằng `limit` và `offset`. Tìm cả bốn loại đối tượng qua `/search/places?kind=all&q=Cau%20Giay`.
2. Tải `GET /companies/communes` khi mở bảng xã. Mỗi dòng trong `results` có `ward`, `name`, `examples`. Dùng `site_id` để mở hồ sơ. Giới hạn 5 mẫu mỗi xã, ưu tiên điểm địa chỉ. Tránh gọi lại khi rê bản đồ.
3. Với `basis=address_point`, tìm điểm bằng `/companies/map?q=<site_id>` theo đúng lớp được bật. Với `address_text` hoặc `historic_overlap`, chỉ hiện tên và địa chỉ trong danh sách. Có thể tô sáng vùng xã. Không ghim tâm xã hay tính các hồ sơ này vào số điểm.
4. Xem `GET /companies/address-context?site_id=<site_id>`. Đối chiếu `ward_code` và `text_ward`. Nếu `conflict=true`, hiển thị cả hai mã, để người dùng kiểm tra và giữ nguyên địa chỉ. Chỉ `has_address_point=true` mới có bằng chứng cấp điểm. Địa bàn cũ được gợi ý khi ranh cũ nằm từ 99% trong một đơn vị hiện hành và không phát hiện trùng tên, khác huyện trong dữ liệu đối chiếu. Đây là gợi ý từ dữ liệu mở.
5. Mở `GET /companies/industries?limit=50&offset=0` hoặc lọc `site_id`. Phân biệt `registration` (hồ sơ cùng mã), `name_keyword` (từ khóa), `keyword_conflict` và `conflict` (cần kiểm tra). `unknown` chỉ tính trong tổng hợp. Giữ ngành đăng ký gốc, không đếm đối thủ từ gợi ý này.
6. Đối chiếu với `GET /data/quality`. `by_unit_type` tách xã và phường. `active_sites` loại hồ sơ bị che trùng hoặc đã từ chối, không xác nhận doanh nghiệp còn kinh doanh. `active_missing_industry` cùng mẫu với thống kê gợi ý ngành.

Truy vấn lại `/companies/communes` và `/companies/industries` sau khi đổi gói. Mẫu ngoại thành giới hạn theo xã và đã loại trùng. Không cộng số mẫu này vào tổng hồ sơ có điểm.

Nếu `historic_index=false`, kiểm tra tệp mới. Để tạo lại, từ thư mục `backend` với môi trường Python của dự án và gói đầy đủ, chạy `python -m pipelines.ward_crosswalk`. Khi tệp hỏng, API trả 503 để tránh dùng nhầm dữ liệu.

### 2. Khách hàng và cạnh tranh

- Mở `GET /market/insights?ward=00166`. Dùng `demand_evidence.observations.signals` để xếp hạng theo số trường, văn phòng, trạm giao thông và chợ trong cùng địa bàn. Hiển thị nhóm đồng hạng. Đọc `demand_evidence.hypotheses` cho giả thuyết nhu cầu, sản phẩm và cách đối chiếu. Bỏ qua mảng `hypotheses` ở cấp gốc nếu dùng bản chi tiết. Chỉ hiển thị một lần.
- Đọc `observations.cafe_labels` cho tối đa 10 tên phổ biến và `competition.comparison.rank_desc` để so mật độ quán trên 10.000 dân. `other_tied_areas` đếm địa bàn khác cùng hạng. Khi `comparison=null`, bỏ hạng. Ví dụ `00541` chưa ghi nhận quán trong OSM. Không kết luận thị trường ít cạnh tranh hay có nhu cầu cao.
- Xem `GET /market/prices?budget_vnd=35000`. Mỗi món có nguồn, ngày kiểm tra và `budget_delta_vnd` bằng giá trừ ngân sách. Số dương là vượt ngân sách. Không có ngân sách thì trường này bằng null. Giá có thể khác giữa các chi nhánh và cỡ ly.
- Với `POST /market/recommendations`, mở `results[].evidence.factors` để giải thích điểm số, phạm vi, trọng số và nguồn. Có thêm điểm giao thông trong nhóm thu hút khách, trừ nhóm đang xét cạnh tranh. Hiển thị `limits`. Khi `top_tie=true` hoặc `status=insufficient_comparison`, tránh chọn một vị trí thắng tuyệt đối. Khi `sensitivity=null`, ẩn độ dịch chuyển.
- Đổi nhãn khảo sát trống thành “Giả thuyết từ dữ liệu địa bàn”. Không dùng tỷ trọng POI làm tỷ trọng khách hàng, không suy ra doanh số hay mức sẵn lòng trả.

### 3. Kiểm tra trước khi demo

Từ `backend`, dùng môi trường dev có dữ liệu thật đã nạp, tắt gọi WeMap và chạy `python -m tests.accept_hanoi`. Lệnh chỉ đọc dữ liệu và gọi API nội bộ. Chạy `python -m pipelines.spatial_audit` để xem mã đối tượng cần đối soát. Gói hiện có 6 POI chưa nằm trong ranh xã và 890 đoạn đường không giao ranh xã. Không tự gán vào xã gần nhất. Kiểm tra hiển thị SDK thật là bước riêng khi nhóm được phép dùng quota.

## Kiểm tra dữ liệu và tìm doanh nghiệp

Giữ `ten_cu_tham_khao.csv` và `Loi_vao_ngo.geojson` trong `data/exports/hanoi/`. Giữ `data/raw/hanoi_network.npz` cùng kỳ với `hanoi_osm.json`. Dùng tọa độ [kinh độ, vĩ độ] và giữ số 0 đầu mã địa bàn.

Các đường dẫn dưới đây dùng tiền tố `/api/v1`. Frontend có thể chuyển tiếp GET và các POST phân tích trong danh sách cho phép. Gọi sau thao tác chọn của người dùng và bỏ kết quả cũ khi bộ lọc thay đổi.

| Mục tiêu | Cách gọi | Cách hiển thị |
|---|---|---|
| Kiểm tra dữ liệu | GET `/data/quality` | Hiển thị summary, wards và unassigned riêng. Đếm hồ sơ và vị trí riêng. |
| Tìm tên, địa chỉ, mã đăng ký | GET `/search/places?kind=company&q=HN-98645` | Giữ site_id, method, tier, source, verified. Chỉ vẽ nếu lng và lat khác null. |
| Xem lớp mở rộng | Thêm `extended=true` khi tìm. Khi vẽ dùng [các tier và phân trang](https://github.com/PhamDucc/VietMarket-Map/blob/main/docs/company-extension.md). | V là lớp đã duyệt. A/B tham khảo mặc định. C/I/E tùy chọn. Không vẽ R/N/Z thành trụ sở. |
| Kiểm tra xung đột | GET `/companies/enrichment?limit=50` | candidate và suggested_industry chỉ là gợi ý thẩm định. |
| Tra tên cũ | GET `/regions/aliases?q=bach%20khoa` | Cho chọn mã mới, kể cả khi chỉ có một gợi ý. |
| Tìm lối vào | GET `/regions/alley-entrances?site_id=...` | Tách biểu tượng lối vào, không cộng vào số điểm địa chỉ. |
| Dân số | GET `/regions/01/profile` | 8.807.523 người tham chiếu từ 126 xã/phường năm 2025. |

Mốc kiểm tra Anh/103 gồm 19.470 hồ sơ, 691 thiếu địa chỉ và 17.775 thiếu ngành. Sáu lớp địa chỉ có 3.340 hồ sơ tại 1.527 vị trí thuộc 52 địa bàn. Chỉ 51 hồ sơ đã duyệt. Chưa có mẫu số để tính tỷ lệ bao phủ toàn bộ doanh nghiệp Hà Nội.

## Từ chọn phường tới quyết định

1. Mở `GET /market/segments?ward=00166` và `GET /market/insights?ward=00166`. Tách số liệu quan sát, giả thuyết về nhu cầu và bằng chứng còn thiếu. Không diễn giải số trường, văn phòng hoặc trạm xe thành số khách.
2. Bộ giá có 14 món thuộc bốn nhóm từ [Highlands](https://www.highlandscoffee.com.vn/vn/ca-phe-truyen-thong.html), [Cộng](https://www.congcaphe.com/thucdon), [AHA](https://menu.ahacafe.vn/), [The Coffee House](https://info.thecoffeehouse.com/collections/ca-phe-viet-nam) và [Trung Nguyên Legend](https://trungnguyenlegendcafe.net/product/express-sua-da/). Món [Legend Cà Phê Sữa Đá](https://trungnguyenlegendcafe.net/product/legend-ca-phe-sua-da-3/) là phiên bản 12 oz.
3. Với [ba dịch vụ thị trường](market-services.md), dùng `observed_rank` cho hạng có bằng chứng, `rank` để khám phá. Có 71/126 địa bàn có quan sát cafe. Thiếu dữ liệu cạnh tranh không chứng minh nhu cầu cao.
4. Gửi `POST /market/recommendations` với `{"ward":"00166","evidence_only":true}`. Bộ lọc yêu cầu có đối thủ và ít nhất 5 POI bất kỳ, chỉ là ngưỡng thử nghiệm. Đọc `sensitivity.shift_m` khi có. Không dùng số cố định từ bản trước.
5. Gửi `POST /market/isochrones` với `{"lng":105.8,"lat":21.03,"mode":"walk","direction":"inbound","minutes":[5,10,15]}`. Dùng inbound khi khách đi tới cửa hàng, outbound khi xuất phát từ cửa hàng. Các vùng tích lũy không cộng dồn. Với `POST /locations/analyze` gửi lng, lat và đọc counts đủ chín nhóm cùng company_sites_by_tier.

Giữ ghi công © OpenStreetMap contributors, ODbL 1.0 trên lớp OSM và WeMap trên nền. Tệp nội bộ, khóa và biến môi trường nằm ngoài Git.

## WeMap và dữ liệu dự phòng

Backend mặc định ở chế độ ngoại tuyến. Để kiểm thử khi chưa được cấp thêm lượt, dùng các ví dụ dưới đây và **không khởi tạo SDK với token thật**. Mở trang có token hoặc gõ vào WeGeocoder gốc của SDK có thể phát sinh truy vấn riêng. Không chạy đồng thời hai thanh tra cứu cho cùng một thao tác.

| Đích | Yêu cầu mẫu sau tiền tố `/api/v1` | Cách dùng |
|---|---|---|
| Kiểm tra trạng thái | GET `/wemap/status` | `enabled`, `used`, `remaining` áp dụng cho tiến trình backend. `provider_quota=null` nghĩa là chưa biết quota tài khoản. |
| Chuẩn bị xác minh | GET `/wemap/queue?offset=0&limit=20` | Nhóm địa chỉ chuẩn hóa, loại nhóm chỉ gồm A/B, ưu tiên số hồ sơ cần xác minh và hồ sơ mới có tuyến. Dùng site_id của dòng để mở chi tiết. Xem danh sách không gọi mạng. |
| Mở hồ sơ | POST `/wemap/company` với `{"site_id":"HN-98645"}` | Đọc `local`, `candidates`, `reason`. Giữ riêng điểm gốc và ứng viên. Chỉ V được gắn nhãn đã duyệt. |
| Tìm tổng hợp | POST `/wemap/search` với `{"q":"Cầu Giấy","kind":"all","limit":8}` | Hiện hai nhóm `wemap` và `local`. Dùng `preferred` để sắp thứ tự. Giữ tra cứu mã số thuế và mã hồ sơ trong hệ thống. |
| Đối chiếu POI | POST `/wemap/poi` với `{"center":[105.8,21.03],"q":"Cafe","category":"cafe","radius_m":800}` | Kết quả theo tên trong bán kính. Bộ lọc ngành chỉ áp dụng cho POI nội bộ. Không cộng hai danh sách để thống kê. |
| Chỉ đường | POST `/wemap/directions` với cặp điểm bên dưới | Vẽ `geometry` dạng LineString. Đọc mét từ distance_m, giây từ duration_s và nhãn nguồn từ source. |
| So sánh khả năng tiếp cận | POST `/wemap/location` với cùng cặp điểm và thêm `"target_minutes":10` | Đọc trip, within_target, straight_m và destination_analysis.rings. Chỉ đo một chuyến tới điểm bán. |

```json
{
  "origin": [105.8, 21.03],
  "destination": [105.801, 21.031],
  "mode": "walk",
  "request_wemap": false
}
```

Ví dụ minh họa định dạng. Khi demo, chọn hai điểm gần nhau trên đường ở Hà Nội. Chấp nhận `walk` và `motorbike`. Khi WeMap tắt, hết ngân sách hoặc lỗi, tuyến dự phòng sử dụng mạng OSM có hướng, hai điểm cách nhau tối đa 5 km đường thẳng và cách đường phù hợp tối đa 100 m. Giới hạn vùng tìm đường có thể bỏ sót tuyến vòng xa. Đọc `fallback_reason` nếu dùng dự phòng, hiển thị thông báo nếu 422 hoặc 503. Không tự vẽ tuyến thay thế.

### Kiểm tra trước khi bật trực tuyến

- Gọi các API phân tích khi bấm nút. Với ô tìm kiếm, đợi ngừng gõ 500 ms, bỏ yêu cầu cũ, tránh gửi một lần cho mỗi phím. Không tự gửi cả hàng đợi.
- Một yêu cầu ngoại tuyến có thể trả `not_requested`, `offline` hoặc `saved`. Proxy frontend trả 403 nếu yêu cầu gọi thật. Chỉ gửi `request_wemap=true` trực tiếp tới backend nội bộ sau khi được duyệt ngân sách, có khóa backend riêng và bật chức năng phía server. Không nhập khóa vào tham số JSON, trình duyệt, Git hay tài liệu.
- Khi triển khai thử, chỉ dùng một tiến trình backend trên máy nội bộ. Ngân sách RAM được đặt lại khi khởi động lại. Tách riêng bộ đếm SDK, công cụ nhập liệu hàng loạt và backend. Cache trong RAM có thời hạn. Lỗi vẫn tính một lượt thử, 429, 503 và timeout sẽ tạm ngừng gửi. Không tự thử lại từ giao diện.
- Với địa chỉ doanh nghiệp, hiển thị trạng thái `priority_review`, `manual_review`, `reject_candidate` cùng lý do. Hàm kiểm tra số nhà, tuyến, ngõ và ranh chỉ giúp chọn thứ tự rà soát. Khi thiếu mã địa bàn gốc, không tự xác nhận trụ sở.
- Chưa kiểm tra quyền của khóa thật với dịch vụ chỉ đường. Nếu chưa xác nhận được quyền dùng dịch vụ, giữ cấu hình ngoại tuyến. Không gán nhãn WeMap cho tuyến OSM.

## Checklist nghiệm thu giao diện

- Đổi lớp xã và POI, kiểm tra phân trang đầy đủ 14.729 POI và 9 danh mục trong bản dữ liệu tham chiếu.
- Chọn một địa chỉ có nhiều hồ sơ. Cửa sổ chi tiết hiển thị đủ mã doanh nghiệp tại điểm đó. Tắt lớp ước tính và thử tìm hồ sơ chỉ có tuyến đường.
- So sánh Cầu Giấy khi bật và tắt yêu cầu đủ bằng chứng. Giữ nguyên mã ngành và bán kính.
- Kiểm tra chỉ đường hai chiều ở phố một chiều. Trình bày được tên nguồn, phương tiện, khoảng cách, thời gian và lý do không có tuyến.
- Khi chưa bật dịch vụ, kiểm tra `GET /wemap/status` trước và sau các thao tác. Bộ đếm lượt đã dùng phải giữ nguyên. Không tra quota thật bằng cách gọi thử.

Nếu cần tích hợp phía server sau khi được cấp phép, các thiết lập trong [Settings](../backend/app/core/config.py) cho phép bật backend, chọn ngân sách và cấp khóa bí mật riêng. Không tái sử dụng khóa phía trình duyệt trong mã máy chủ. Cần bí mật vận hành riêng tối thiểu 24 ký tự, khác khóa WeMap, cấp qua tiêu đề `X-WeMap-Operator` từ máy chủ tin cậy. Giữ backend trong mạng nội bộ, dùng kết nối bảo mật. Không gửi bí mật này tới trình duyệt.
