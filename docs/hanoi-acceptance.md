# VietMarket Map · Bàn giao Hà Nội cho người 1

Mục tiêu là tìm khu vực phù hợp cho quầy đồ uống mang đi. Dùng dữ liệu thứ cấp và giữ rõ nguồn, năm, giới hạn của từng lớp. Phần frontend quản lý WeMap SDK. Backend chạy với dữ liệu cục bộ và không cần khóa WeMap để tái lập các kết quả dưới đây.

## 1. Dựng bản thử

Lấy mã trên main và gói nội bộ `Du_lieu_nhap_backend_Ha_Noi.zip`. Chạy khối Docker Compose ở [Tái lập và nghiệm thu](research-hanoi.md#tái-lập-và-nghiệm-thu) với cơ sở dữ liệu riêng. Chạy migration 0009 và nạp dữ liệu bằng `pipelines.company_map`. Xem [lớp ước tính E](company-extension.md) để bật 2.853 hồ sơ tại 1.241 vị trí. Số liệu bên dưới là mốc kiểm tra khi tắt E. Mặc định backend ở `http://127.0.0.1:8000`. Mở `/docs` để xem cấu trúc tham số. Không đưa khóa, dữ liệu nội bộ hoặc nhật ký lên Git.

## 2. Nối bản đồ và ô thống kê

Dùng tiền tố `/api/v1`. Mã Hà Nội là chuỗi `01`, Cầu Giấy là `00166`. Giữ số 0 đầu mã khi mở CSV. GeoJSON dùng thứ tự kinh độ, vĩ độ.

| Người xem muốn làm gì | API | Kiểm tra trên bộ Hà Nội |
| --- | --- | --- |
| Chọn địa bàn | GET `/regions`, `/regions/coverage` | Việt Nam, 34 tỉnh thành, 126 xã phường Hà Nội và dân số tham chiếu 2025 là 8.807.523 người |
| Tìm đường, địa điểm, công ty | GET `/search/places?q=cau%20giay&kind=all`, `/roads`, `/pois` | Dùng bộ lọc và phân trang. Có 208.148 đối tượng đường và 14.729 POI toàn thành phố |
| Vẽ địa chỉ | GET `/companies/map?limit=2000` | Mặc định 1.754 hồ sơ tại 627 vị trí. Chỉ 2 địa chỉ có `verified=true` |
| Đếm hồ sơ và vị trí | GET `/companies/map/coverage` | Đọc `summary` cho toàn tập đã lọc, `by_ward` cho từng địa bàn |
| Xem độ phủ danh bạ | GET `/companies/coverage` | 19.007 hồ sơ, trong đó 15.602 địa chỉ chuẩn hóa khác nhau có nội dung. Có thể có nhiều hồ sơ cùng một công ty |
| So sánh địa bàn | GET `/scoring/secondary`, `/scoring/secondary.csv` | 71/126 địa bàn có hạng. 55 địa bàn thiếu quan sát quán cà phê. Để trống điểm và hạng khi thiếu dữ liệu |
| So sánh hai tâm | POST `/locations/analyze` | Gửi riêng từng cặp `lng`, `lat`. Hai vòng 400 m và 800 m lồng nhau. Dân số trong vòng là ước tính theo diện tích |

Khi đổi bộ lọc, gửi cùng `ward`, `kind`, `industry`, `q`, `bbox` cho bản đồ và thống kê. API thống kê trả đủ các lớp, không phân trang. Lấy `default_sites` và `default_positions` cho V+A+B. Khi bật thêm C và I, dùng `address_sites` và `address_positions` với 2.640 hồ sơ tại 1.138 vị trí. Với tổ hợp khác, dùng `total` của bản đồ và chỉ đếm tọa độ sau khi tải đủ trang. Xem [quy tắc vẽ](company-map.md) và [hợp đồng API](person-two.md).

- Có 101 mã xã phường xuất hiện trong thống kê toàn bộ lớp, 44 mã có hồ sơ mặc định. Giữ danh sách đủ 126 mã từ ranh giới. Mã vắng mặt chỉ có nghĩa là chưa ghi nhận trong mẫu.
- 8.870 hồ sơ N, Z, R chỉ có mốc hoặc tuyến tham khảo. Nhóm `ward_code=null` gồm 1.940 hồ sơ R chưa gán duy nhất một phường. Một tuyến có thể giao nhiều phường. Không cộng các truy vấn riêng theo phường để tính tổng.
- Cột `cho_duyet_osm` trong `ma_tran_126.csv` là danh sách ứng viên cũ. Không cộng vào các lớp bản đồ mới. Có 6 POI và 890 đối tượng đường chưa gán được cho ranh xã phường. Giữ ở lớp toàn thành phố.

## 3. Xếp hạng và lưới Cầu Giấy

Gọi `GET /api/v1/scoring/secondary.csv?codes=00166` để tải một dòng. Lặp `codes` để chọn nhiều nơi. Proxy GET hiện chỉ chuyển tiếp kiểu nội dung. Dùng liên kết cùng miền với `download="hanoi-secondary.csv"` hoặc tải bằng Blob. Với POST phân tích vị trí, gọi backend từ route máy chủ của frontend. CSV UTF-8 có nguồn, kỳ dữ liệu, đơn vị, trọng số, đóng góp và hai kịch bản cạnh tranh. Bộ lọc giữ thứ hạng trên toàn tập đủ điều kiện. Cầu Giấy đạt 61,57 điểm, hạng 15/71. Chỉ số dùng dân cư, giao thông, điểm thu hút và mức cạnh tranh. Chưa dùng số doanh nghiệp để chấm điểm.

Sau khi nạp ranh và POI, chạy từ gốc dự án.

```sh
docker compose exec backend python -m pipelines.cau_giay_grid /data/exports/hanoi
```

- `luoi_250m.geojson` có 82 ô vuông cắt theo ranh phường, tính diện tích trong EPSG:32648. Dùng `area_m2` cho phần còn lại của ô biên. Dân số từng ô là `null` do thiếu dữ liệu đủ chi tiết.
- `mau_chuoi.geojson` tách 10 điểm khớp tiền tố tên chuỗi khỏi số quán còn lại trong lưới. Các điểm cùng nhóm và cùng tên được gom theo khoảng cách 20 m. Điểm giao thông được giữ theo mã OSM.
- `doi_chieu_chuoi.json` ghi nhận 9/10 điểm nằm trong ô có trường học, chợ hoặc điểm giao thông. Các ô này chiếm khoảng 69,8% diện tích phường. Mẫu nhỏ, cùng nguồn với lưới, chỉ dùng để đối chiếu vị trí. Chưa đo hành vi, sở thích hoặc doanh thu.

Ghi công © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0 và giữ thông tin nguồn ranh VPD 5.2.0. Chỉ chia sẻ nội bộ bộ dữ liệu đã được cấp quyền sử dụng.

## 4. Kiểm tra WeMap ngoại tuyến

Trên máy còn bộ nhớ đệm gốc, chạy `python tools/business/wemap_usage.py data/raw/hanoi_live`. Không cần nhập khóa. Gói bàn giao không chứa bộ nhớ đệm này. Hai nhật ký cũ ghi 2 và 3 lần thử, trong đó có một HTTP 503. Không có số dư từ nhà cung cấp. Hiển thị “Chưa xác định” cho `account_quota_remaining=null`. Chỉ chủ tài khoản hoặc người có quyền xem thống kê mới có thể xác nhận hạn mức của khóa dùng chung. Xem [cách đọc nhật ký](hanoi-fieldwork.md).
