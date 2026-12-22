# VietMarket Map Hà Nội · Bàn giao người 1

## Kiểm tra dữ liệu và tìm doanh nghiệp

Dùng mã mới trên main, giữ PostgreSQL ở migration 0010 và [nạp dữ liệu Hà Nội](research-hanoi.md). Thêm hai tệp nội bộ `ten_cu_tham_khao.csv` và `Loi_vao_ngo.geojson` vào `data/exports/hanoi/`. Nếu thiếu, chỉ hai API tương ứng trả 503. Giữ `data/raw/hanoi_network.npz` cùng kỳ với `hanoi_osm.json`. Dùng tọa độ [kinh độ, vĩ độ] và giữ số 0 đầu mã phường.

Các đường dẫn dưới đây dùng tiền tố `/api/v1`. Frontend có thể chuyển tiếp GET và các POST phân tích trong danh sách cho phép. Gọi sau thao tác chọn của người dùng và bỏ kết quả cũ khi bộ lọc thay đổi.

| Mục tiêu | Cách gọi | Cách hiển thị |
|---|---|---|
| Kiểm tra dữ liệu | GET `/data/quality` | Hiển thị summary, wards và unassigned riêng. Đếm hồ sơ và vị trí riêng. |
| Tìm tên, địa chỉ, mã đăng ký | GET `/search/places?kind=company&q=HN-98645` | Giữ site_id, method, tier, source, verified. Chỉ vẽ nếu lng và lat khác null. |
| Xem lớp mở rộng | Thêm `extended=true` khi tìm. Khi vẽ dùng [các tier và phân trang](company-extension.md). | V là lớp đã duyệt. A/B tham khảo mặc định. C/I/E tùy chọn. Không vẽ R/N/Z thành trụ sở. |
| Kiểm tra xung đột | GET `/companies/enrichment?limit=50` | candidate và suggested_industry chỉ là gợi ý thẩm định. |
| Tra tên cũ | GET `/regions/aliases?q=bach%20khoa` | Cho chọn mã mới, kể cả khi chỉ có một gợi ý. |
| Tìm lối vào | GET `/regions/alley-entrances?site_id=...` | Tách biểu tượng lối vào, không cộng vào số điểm địa chỉ. |
| Dân số | GET `/regions/01/profile` | 8.807.523 người tham chiếu từ 126 xã/phường năm 2025. |

Mốc kiểm tra của gói nội bộ gồm 19.007 hồ sơ, 691 hồ sơ thiếu địa chỉ, 17.312 thiếu ngành. Bật sáu lớp địa chỉ được 2.936 hồ sơ, 1.316 vị trí, 52 địa bàn và 2 hồ sơ đã duyệt. Chưa có mẫu số để tính tỷ lệ bao phủ toàn Hà Nội.

## Từ chọn phường tới quyết định

1. Mở `GET /market/segments?ward=00166` và `GET /market/insights?ward=00166`. Tách số liệu quan sát, giả thuyết về nhu cầu và bằng chứng còn thiếu. Không diễn giải số trường, văn phòng hoặc trạm xe thành số khách.
2. Mở `GET /market/prices?budget_vnd=32000` để so sánh ba nhóm đồ uống của [Highlands](https://www.highlandscoffee.com.vn/vn/ca-phe-truyen-thong.html) và [Cộng](https://www.congcaphe.com/thucdon). Giữ liên kết từng món và ngày kiểm tra. Giá tham khảo toàn chuỗi, chưa xác định giá từng chi nhánh.
3. Với [ba dịch vụ thị trường](market-services.md), dùng `observed_rank` cho hạng có bằng chứng, `rank` để khám phá. Có 71/126 địa bàn có quan sát cafe. Thiếu dữ liệu cạnh tranh không chứng minh nhu cầu cao.
4. Gửi `POST /market/recommendations` với `{"ward":"00166","evidence_only":true}`. Bộ lọc yêu cầu có đối thủ và ít nhất 5 POI bất kỳ, chỉ là ngưỡng thử nghiệm. Đọc `sensitivity.shift_m` khi có. Bỏ trọng số cạnh tranh ở Cầu Giấy có thể đổi điểm đầu khoảng 2,11 km. Nếu thiếu điểm so sánh, không khẳng định vị trí tối ưu.
5. Gửi `POST /market/isochrones` với `{"lng":105.8,"lat":21.03,"mode":"walk","direction":"inbound","minutes":[5,10,15]}`. Dùng inbound khi khách đi tới cửa hàng, outbound khi xuất phát từ cửa hàng. Các vùng tích lũy không cộng dồn. Với `POST /locations/analyze` gửi lng, lat và đọc counts đủ chín nhóm cùng company_sites_by_tier.

Giữ ghi công © OpenStreetMap contributors, ODbL 1.0 trên lớp OSM và WeMap trên nền. Tệp nội bộ, khóa và biến môi trường nằm ngoài Git.
