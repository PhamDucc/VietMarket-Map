# VietMarket Map · Lớp E cho bản đồ doanh nghiệp Hà Nội

**Bật lớp E khi người dùng muốn xem thêm địa chỉ ước tính.** Giữ V, A, B làm lựa chọn mặc định. Lớp E có 296 hồ sơ tại 188 vị trí, trong đó 10 vị trí đã có trên lớp V+A+B+C+I. Có 50 hồ sơ E mang cờ nghi trùng tên và địa chỉ trong danh bạ. Chỉ lớp V đã xác minh địa chỉ.

## Nạp vào backend

Lấy mã main có migration 0010. Với dự án mới, giải nén gói dữ liệu nội bộ `Du_lieu_nhap_backend_Ha_Noi.zip` ở gốc repo và làm theo [quy trình nhập Hà Nội](research-hanoi.md#tái-lập-và-nghiệm-thu). Khi đã nạp đúng bộ 19.007 hồ sơ và bản đồ cũ, chỉ cần bổ sung tệp `data/exports/hanoi/company_extension.jsonl.gz` từ gói mới và chạy từ gốc repo.

```sh
docker compose up -d --build db backend
docker compose exec backend alembic upgrade head
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_extension.jsonl.gz --extension
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_extension.jsonl.gz --extension --apply
```

Lệnh áp chót kiểm tra cấu trúc trước khi ghi. Lệnh cuối kiểm tra định danh và ranh trong PostGIS, sau đó thay toàn bộ lớp E trong một giao dịch. Chỉ dùng tệp đầy đủ cùng kỳ với danh bạ. Khi đổi đợt dữ liệu, tạo lại cả lớp cơ sở và E. Không cần API key cho các thao tác này.

## Tích hợp giao diện

Dùng tiền tố `/api/v1`. Ví dụ dưới đây bỏ qua phân trang ở các dòng thống kê.

| Lựa chọn | GET | Hồ sơ | Vị trí |
| --- | --- | ---: | ---: |
| Mặc định | `/companies/map` | 1.754 | 627 |
| Thêm C và I | `/companies/map?tier=V&tier=A&tier=B&tier=C&tier=I` | 2.640 | 1.138 |
| Chỉ E | `/companies/map?tier=E` | 296 | 188 |
| Mọi điểm địa chỉ | `/companies/map?tier=V&tier=A&tier=B&tier=C&tier=I&tier=E&limit=2000&offset=0` | 2.936 | 1.316 |
| Điểm địa chỉ tại Cầu Giấy | `/companies/map?tier=V&tier=A&tier=B&tier=C&tier=I&tier=E&ward=00166` | 273 | 68 |

- Đặt công tắc **E · Ước tính mở rộng** ở trạng thái tắt. Khi bật, truyền lại đầy đủ các `tier` đang chọn. Mỗi trang mặc định 500, tối đa 2.000. Tăng `offset` bằng số đối tượng đã tải đến khi `has_more=false`. Với 2.936 hồ sơ, trang thứ hai bắt đầu từ 2.000 khi trang đầu lấy đủ 2.000.
- Gọi `GET /api/v1/companies/map/coverage?include_extended=true` cùng các bộ lọc địa bàn, ngành, từ khóa và khung bản đồ. Dùng `summary.address_sites` và `address_positions` cho đủ sáu lớp địa chỉ. `default_sites` và `default_positions` luôn theo V+A+B. Với tổ hợp tùy chọn, dùng `total` của bản đồ và đếm vị trí sau khi tải đủ trang.
- Khi chọn E cùng mốc hoặc đường, hệ thống ưu tiên điểm E theo `properties.site_id` trước khi lọc địa lý. 258 hồ sơ đã có tuyến R, 11 có mốc N và 27 lần đầu có dữ liệu không gian. Tổng cả điểm, mốc và tuyến là 11.537 hồ sơ riêng biệt. Tắt E để xem mốc hoặc tuyến ban đầu. Đừng cộng hai lần cùng một ID.
- Gom các hồ sơ cùng tọa độ thành cụm. Hiện `properties.label`, phương pháp, lý do, mã phường và nguồn. `verified=false` cho mọi điểm E. Tránh diễn giải khoảng cách đến đường thành sai số GPS. Chỉ dùng địa chỉ đã duyệt trong chỉ tiêu xác minh. Không dùng điểm E để khẳng định cơ sở đang hoạt động hoặc đã có khách hàng tại đó.

## Nguồn và cách tính

| `method` | Hồ sơ | Giới hạn |
| --- | ---: | --- |
| `building_alias` | 87 | Đối chiếu tên và biến thể với 15 tòa nhà OSM, địa chỉ và đường. Dùng điểm đại diện tòa nhà. Có 16 hồ sơ HUD3 thiếu ranh lịch sử, được gắn lý do riêng sau khi đối chiếu dải số, tòa nhà, quận và phường mới. |
| `address_range` | 8 | Toàn bộ dải số và tên đường trùng với một đối tượng OSM duy nhất trong địa bàn. |
| `extended_interpolation` | 118 | Hai số nhà cùng chẵn lẻ kẹp số cần tìm, mỗi phía tối đa 40 số, tổng chênh tối đa 48 số. Đoạn dài 3–260 m, nằm trong ranh đầu vào và cùng một phường hiện tại. Mỗi mốc và điểm ước tính cách đường tương ứng tối đa 60 m. |
| `alley_number` | 0 | Khớp số nhà trong ngõ. Chỉ chấp nhận mốc OSM nhất quán với tuyến và ranh. |
| `alley_interpolation` | 61 | Hai mốc kẹp số nhà trên đoạn ngõ dài 3–150 m. 58 hồ sơ dùng ít nhất một giao ngách có số. |
| `alley_mouth_estimate` | 22 | Nội suy từ giao với đường mẹ tới số nhà hoặc giao ngách cùng chẵn lẻ. Đoạn dài 3–100 m. |

[Hướng dẫn hiển thị ngõ](hanoi-alleys.md) giải thích độ tin cậy của 83 hồ sơ mới và lớp lối vào tách riêng.

Trong thử nghiệm ban đầu trên 914 địa chỉ OSM có sẵn mốc lân cận, sai số trung vị là 9,1 m và 90,7% cách tọa độ tham chiếu tối đa 50 m. Đây là phép kiểm tra nội suy nội bộ. Nhóm chưa đo sai số thực địa của 118 hồ sơ.

Tạo lại tệp sau khi đã có lớp cơ sở, danh bạ và các tệp OSM cục bộ cùng kỳ. Dùng Python 3.12 và Shapely 2.

```sh
python tools/business/company_extension.py data/exports/hanoi data/raw data/exports/hanoi/company_extension.jsonl.gz
```

Giữ ghi công © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0 và ranh VPD 5.2.0. Chỉ dùng gói dữ liệu nội bộ trong nhóm. Không đưa danh bạ, tệp dữ liệu, khóa hay tệp môi trường lên Git.
