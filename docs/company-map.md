# Hà Nội · Lớp doanh nghiệp cho người làm frontend

Dùng `GET /api/v1/companies/map` để vẽ bản đồ. Khi không truyền `tier`, API trả V, A và B. Chỉ V có `verified=true`. Từng hồ sơ có một `site_id`. Nhiều hồ sơ có thể trùng tên, mã hoặc cùng một tòa nhà. Gom điểm theo cặp tọa độ, giữ danh sách hồ sơ trong cửa sổ chi tiết. Không cộng thêm kết quả từ `/companies/candidates`.

Muốn có thêm 296 hồ sơ ước tính, xem [lớp E và cách tích hợp](company-extension.md). Các số liệu ở dưới áp dụng khi tắt E.

## Nạp dữ liệu cho bản chạy thử

Dùng nhánh main có migration 0010. Giải nén gói dữ liệu riêng trong thư mục dự án để có `data/raw` và `data/exports/hanoi`. Giữ một bản riêng nếu đã có dữ liệu làm việc. Lệnh dưới đây dùng Docker Compose từ gốc repo và một DB riêng cho Hà Nội.

```sh
docker compose up -d --build db backend
docker compose exec backend alembic upgrade head
docker compose exec backend python -m pipelines.admin --apply
docker compose exec backend python -m pipelines.companies /data/exports/hanoi/danh_ba_tong_hop.csv --approved /data/exports/hanoi/da_duyet.geojson --apply
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_map.jsonl.gz --apply
```

Nếu đã nạp đúng bộ 19.007 hồ sơ, 2 điểm duyệt và ranh Hà Nội, chỉ cần cập nhật mã, chạy migration và lệnh cuối. Bỏ `--apply` ở lệnh cuối để kiểm tra cấu trúc và đếm bản ghi trước khi kết nối DB. Bản đồ dùng tệp cục bộ. Không cần khóa hay tra cứu trực tuyến. Để có thêm POI, đường và API thẩm định cũ, xem [hướng dẫn chung](research-hanoi.md).

## Phân lớp và số liệu đối chiếu

Dữ liệu danh bạ ngày 20/12/2026. Nguồn hình học © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, bản trích xuất 18/12/2026 và ranh VPD 5.2.0. Giữ dòng ghi công khi hiển thị và xuất dữ liệu.

| tier | Hồ sơ | Cách vẽ và giới hạn |
| --- | ---: | --- |
| V | 2 | Xanh lá. Địa chỉ đã duyệt từ dữ liệu lưu trước |
| A | 1.309 | Xanh dương. Khớp số nhà, tên đường, ranh cũ và ranh mới, cách tuyến cùng tên tối đa 60 m |
| B | 443 | Cam. Vị trí tham khảo có bằng chứng chưa đầy đủ |
| C | 437 | Mặc định ẩn. Cần rà lại vì thiếu hoặc mâu thuẫn bằng chứng |
| I | 449 | Mặc định ẩn. Điểm nội suy. Có 303 hồ sơ dùng hai số nhà và 146 hồ sơ có dùng giao điểm ngõ đánh số |
| N | 179 | Mặc định ẩn. Mốc số gốc hoặc số lân cận, ví dụ số 12 cho địa chỉ 12A. Dùng ký hiệu mốc riêng |
| Z | 797 | Mặc định ẩn. Địa danh hoặc khu vực OSM. Chỉ dùng để định hướng |
| R | 7.894 | Mặc định ẩn. Vẽ đường hoặc ngõ trong địa bàn khớp. Giữ nguyên hình học tuyến, tránh gắn ghim giữa đường |

Mặc định có **1.754 hồ sơ tại 627 vị trí**. Bật thêm C và I có **2.640 hồ sơ tại 1.138 vị trí**. Những vị trí này chưa chứng minh doanh nghiệp đang hoạt động tại đó. Lớp N, Z và R chỉ định hướng. Tổng 11.510 hồ sơ có thông tin không gian ở các mức khác nhau. Trong 7.497 hồ sơ còn lại, 691 thiếu địa chỉ, 6.804 chưa đủ bằng chứng và 2 trùng mã cùng địa chỉ với hồ sơ đã duyệt. Không suy ra độ phủ của toàn bộ doanh nghiệp Hà Nội từ mẫu này.

## Hợp đồng API

Dùng `GET /api/v1/companies/map/coverage` cho thống kê tất cả các lớp và `GET /api/v1/scoring/secondary.csv` để tải bảng xếp hạng. Xem [hướng dẫn kiểm tra kết quả](hanoi-acceptance.md).

Các quy tắc sau áp dụng cho `GET /api/v1/companies/map`.

- Mỗi phản hồi là một GeoJSON FeatureCollection WGS84 theo thứ tự kinh độ, vĩ độ. Dùng `feature.properties.site_id` làm định danh. Giá trị này bằng `feature.properties.id`. Trường `properties` có `tier`, `verified`, `review`, `name`, `address`, `registration_code`, `kind`, `industry`, `method`, `label`, `ward_code`, `reason`, `osm_ids` và `attribution`. Các trường `historic_id`, `street_id`, `distance_m`, `span_m` có thể trống. Khoảng cách đến đường và độ dài đoạn là xấp xỉ tính bằng mét, không phải sai số GPS.
- Truyền lặp `tier` để chọn nhiều lớp. Khi truyền giá trị, nêu đủ các nhóm muốn xem. `q` hỗ trợ tên, địa chỉ không dấu, mã số và ID. Có thể lọc thêm `ward`, `kind`, `industry`, `bbox=west,south,east,north`. Đường qua nhiều phường có thể có `ward_code=null` và vẫn xuất hiện khi lọc theo phường giao cắt.
- Phân trang ổn định theo `id`, mặc định 500, tối đa 2.000. Khi `has_more=true`, tăng `offset` bằng số đối tượng vừa nhận. Hủy truy vấn cũ khi đổi bộ lọc. Tổng `total` là số hồ sơ. Đừng đếm lại các tuyến cắt nhiều phường khi gộp các lần tải.
- Vẽ `Point` cho lớp điểm và `LineString` hoặc `MultiLineString` cho R. Tách N, Z, R khỏi số doanh nghiệp ở vị trí cụ thể. `/companies/coverage`, các phép tính thị trường và `review` vẫn theo quy trình duyệt cũ.

```text
GET /api/v1/companies/map?limit=2000
GET /api/v1/companies/map?tier=V&tier=A&tier=B&tier=C&tier=I&limit=1000&offset=0
GET /api/v1/companies/map?tier=I&ward=00166
GET /api/v1/companies/map?tier=R&q=Duy%20Tan
GET /api/v1/companies/map?tier=N&tier=Z&bbox=105.75,20.97,105.86,21.08
```

## Tạo lại bằng dữ liệu đã có

Dùng Python 3.12 và Shapely 2. Tệp ranh lịch sử có trong gói dữ liệu. Chỉ cần osmium 4.4 khi dựng lại ranh từ bản PBF cục bộ cùng kỳ.

```sh
python tools/business/historic_wards.py vn-hanoi.osm.pbf data/raw
python tools/business/company_map.py data/exports/hanoi data/raw data/exports/hanoi/company_map.jsonl.gz
python -m unittest discover -s tools/business
```

Lệnh thứ hai đọc `danh_ba_tong_hop.csv`, `doanh_nghiep_cho_duyet.csv`, ranh 126 xã/phường, ranh lịch sử, chỉ mục số nhà, tòa nhà và đường. Một lần chạy đối chiếu cả danh bạ. Hệ thống giữ kết quả yếu ở lớp riêng, không suy số nhà từ số tầng hay số ngõ. Nội suy dùng hai mốc cùng chẵn lẻ bao quanh số cần tìm, cách nhau tối đa 180 m và 24 số. Nếu dùng giao điểm ngõ, giới hạn còn 120 m và 16 số. Toàn đoạn phải nằm trong ranh đối chiếu và cùng một xã/phường hiện hành. Cả hai mốc và điểm nội suy đều cách tuyến cùng tên tối đa 60 m. Đây là ngưỡng kỹ thuật, chưa được kiểm định thực địa.

Tệp nạp chứa từng ID và danh tính tương ứng. Nạp lại thay thế bằng chứng đúng các ID có trong tệp, kể cả xóa bằng chứng cũ nếu kết quả mới trống. Sai tên, địa chỉ, mã số hoặc hình học sẽ hủy giao dịch. Khi danh tính thay đổi, bằng chứng cũ bị xóa. Hồ sơ bị từ chối hoặc đánh dấu không khớp sẽ không hiện. Quyết định xác minh được ưu tiên. Không commit tệp dữ liệu hoặc khóa truy cập.
