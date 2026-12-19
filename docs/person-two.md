# VietMarket Map · Bàn giao backend và dữ liệu Hà Nội

Nhánh `Anh/10-handoff` chứa toàn bộ thay đổi từ `Anh/01-safe-ingestion` đến `Anh/09-data-quality`. Các nhánh nối tiếp nhau. Để xem riêng một tính năng, so sánh với nhánh ngay trước. Để chạy bản tổng hợp, chỉ cần lấy nhánh cuối. Người 1 giữ mã frontend, SDK và tương tác bản đồ.

## Dựng bản minh họa

Dùng Docker Compose và một cơ sở dữ liệu riêng cho bản minh họa. Giải nén gói dữ liệu đi kèm vào gốc repo để có thư mục `data/raw`. Giữ nguyên tệp ghi công. Đọc hướng dẫn cấu hình cục bộ trong README của dự án. Không đưa khóa thật vào mã nguồn, lịch sử lệnh, JSON mẫu hay Git.

```sh
docker compose up -d --build db backend
docker compose exec backend alembic upgrade head
docker compose exec backend python -m pipelines.admin
docker compose exec backend python -m pipelines.admin --apply
docker compose exec backend python -m pipelines.streetmap roads --file /data/raw/roads.json
docker compose exec backend python -m pipelines.streetmap pois --file /data/raw/pois.json
```

Mở [Swagger](http://localhost:8000/docs) và [kiểm tra kết nối](http://localhost:8000/health) nếu dùng cổng mặc định. `docker compose up -d --build frontend` khởi động giao diện hiện có. Các tính năng mới của API cần được nối vào frontend.

| Lớp | Đầu vào và kiểm tra |
| --- | --- |
| Việt Nam, tỉnh/thành | `vn_34.geojson`, mã tỉnh dạng chuỗi 2 chữ số. Hợp nhất để tạo lớp `VN`. |
| Hà Nội | `hn_126_danso_2025.geojson`, kiểm 51 phường và 75 xã, mã 5 chữ số. Mã cha `01`, phiên bản `VN-2025`. |
| Dân số | 8.807.523 người theo bộ tham chiếu 2025. Trường nguồn và kỳ đi kèm từng xã. Mật độ tính bằng người/km². |
| Mạng đường | Tệp mẫu có 4.288 đối tượng đường sau cắt ranh, giao 7 xã/phường ở khu vực Cầu Giấy. Một tuyến có thể giao nhiều đơn vị. |
| POI | 11.667 đối tượng sau cắt ranh, có điểm trong 126 đơn vị. Số lượng theo từng loại phụ thuộc phạm vi đóng góp vào OSM. |
| Doanh nghiệp | Mẫu riêng 100 hồ sơ, 87 địa chỉ và 8 mã doanh nghiệp 10 chữ số khác nhau. Chưa duyệt tọa độ. Văn phòng OSM là POI. |
| Khảo sát | Chưa có phiếu thật. Xem [bảng hỏi và quy tắc xử lý](customer-survey.md). |

Ranh giới cộng đồng lấy từ [Vietnamese Provinces Database v5.2.0](https://github.com/thanglequoc/vietnamese-provinces-database/releases/tag/v5.2.0). Đối chiếu với [danh mục hành chính](https://xaydungchinhsach.chinhphu.vn/bang-danh-muc-va-ma-so-cua-34-tinh-thanh-moi-cac-don-vi-hanh-chinh-cap-xa-moi-11925070418263625.htm). Dân số lấy từ [đề án sắp xếp 2025](https://cdn.thuvienphapluat.vn/uploads/DanLuat-BanAn/2025/3/danh-muc-dvhc-du-kien.pdf). Nêu rõ giới hạn về hình học và thời điểm khi trình bày.

Đường và POI sử dụng dữ liệu [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright). Hiển thị ghi công khi bật lớp. Giữ thời điểm trích xuất trên tệp nguồn. Ngày nhập trong cơ sở dữ liệu có thể khác ngày trích xuất. Có thể nạp từng ô bổ sung. Kiểm tra lỗi từ dịch vụ, lưu lại ô đã xử lý và đối chiếu vùng giao nhau. Thực hiện tuần tự trong giới hạn của nguồn. Mã OSM ngăn nạp trùng cùng đối tượng, hai mã vẫn có thể chỉ một cơ sở thực.

```sh
docker compose exec backend python -m pipelines.streetmap roads --bbox 21.0176,105.7786,21.042,105.8014
```

Lệnh trên dùng thứ tự **nam, tây, bắc, đông** của Overpass. Thay `roads` bằng `pois` để lấy điểm. Bbox trên API bản đồ theo **tây, nam, đông, bắc**. GeoJSON dùng WGS84 và [kinh độ, vĩ độ].

## Danh bạ và WeMap

Trên máy có Python 3.12, đặt mẫu vào `data/raw/danh_ba.csv` hoặc dùng công cụ đọc [danh bạ công khai của Hà Nội](https://hanoi.gov.vn/thong-tin-doanh-nghiep) theo từng đợt. Dùng thư mục làm việc riêng cho từng nguồn. Khi dùng công cụ lấy danh sách, tệp danh_ba.csv được xuất lại từ SQLite trong thư mục hiện tại. Tránh ghi đè CSV do nhóm tự quản lý.

```sh
cd data/raw
python ../../tools/business/lay_danh_sach.py --pages 1 --details 2
python ../../tools/business/toa_do.py danh_ba.csv
```

Kiểm tra điều kiện khai thác, quyền lưu kết quả, hạn mức và [WeMap Search v2](https://docs.wemap.asia/api-docs/geocode/v2/search) trước khi chạy trực tuyến. Công cụ danh bạ kiểm tra robots, lưu tiến độ và dừng khi bị chặn. Dừng nếu cấu trúc trang thay đổi. Đối chiếu số hồ sơ, mã số thuế và ngành còn thiếu. Địa chỉ đăng ký chưa chứng minh cơ sở đang bán hàng tại đó.

```sh
python ../../tools/business/toa_do.py danh_ba.csv --live --limit 5 --delay 2
python ../../tools/business/toa_do.py --publish duyet.csv
cd ../..
```

1. Lệnh ngoại tuyến chỉ đếm và lập danh sách. Lệnh có `--live` hỏi khóa ẩn tại máy, tra từng địa chỉ duy nhất, lưu kết quả vào SQLite và tạm dừng nếu nhận 429. Chỉ đặt hạn mức phù hợp với gói của nhóm. Thử nghiệm phần này dùng phản hồi mô phỏng.
2. Đối chiếu file `ung_vien.csv` theo số nhà, ngõ, đường, địa danh cũ và mới, mã xã dự kiến và ranh GIS. Giữ riêng cơ sở chung địa chỉ. Cần thêm bằng chứng khi thiếu số nhà. Tránh lấy tâm phường làm điểm doanh nghiệp.
3. Tự tạo `duyet.csv` gồm `site_id,ung_vien,bang_chung` cho các điểm đã kiểm tra. Chạy lệnh xuất ở trên để tạo `da_duyet.geojson`. Lưu chuỗi mã có số 0 đầu. Mỗi cơ sở chỉ chọn một điểm.
4. Nạp danh bạ trước khi có kết quả bằng lệnh đầu bên dưới. Dùng lệnh thứ hai khi đã có file duyệt. Có thể thêm `--outcomes /data/raw/outcomes.csv` với các cột `site_id,ten,dia_chi,review,bang_chung` để ghi nhận `unmatched` hoặc `rejected`. Bỏ `--apply` để chỉ kiểm tra số dòng và địa chỉ trong danh bạ.

```sh
docker compose exec backend python -m pipelines.companies /data/raw/danh_ba.csv --apply
docker compose exec backend python -m pipelines.companies /data/raw/danh_ba.csv --approved /data/raw/da_duyet.geojson --apply
```

CSV đầu vào yêu cầu `site_id,ten,dia_chi`. Các cột thêm gồm `ma_so,loai_hinh,nganh,tinh_trang,nguon`. Mã 13 chữ số lưu ở hồ sơ cơ sở. Số pháp nhân xác định được tính theo mã 10 chữ số riêng biệt. Khi tên, địa chỉ chuẩn hóa hoặc mã đăng ký thay đổi, hệ thống bỏ điểm đã duyệt và giữ lịch sử duyệt. Danh sách mặc định có cả hồ sơ thiếu vị trí. Chỉ đưa `review=verified` lên bản đồ. Tỷ lệ xác minh là tỷ lệ trong tập đã nhập. Thống kê theo phường chỉ gồm hồ sơ đã gán mã.

## Hợp đồng API cho người 1

Dùng tiền tố `/api/v1`. [28 ví dụ JSON](api-examples.json) được sinh từ dữ liệu tổng hợp trong kiểm thử. Tọa độ của vòng tròn được lược bỏ trong ví dụ, API trả Polygon đầy đủ. Proxy frontend hiện chuyển tiếp GET. Với POST, gọi backend từ route phía máy chủ của frontend giống luồng xếp hạng hiện tại.

| Phương thức và đường dẫn | Cách dùng |
| --- | --- |
| GET `/regions` | Lần lượt lọc `level=quoc_gia`, `level=tinh`, `level=xa_phuong&parent=01`. |
| GET `/regions/00166/profile`, `/regions/coverage` | Hồ sơ Cầu Giấy, bảng đối soát độ phủ toàn Hà Nội. |
| GET `/roads`, `/pois` | `bbox`, `ward`, `q`, `limit`, `offset`. Nhóm đường qua `highway`, POI qua `category`. Tải tiếp khi `has_more`, kiểm tra `total`. |
| GET `/companies`, `/companies/coverage` | Tìm theo tên, mã số hoặc ID với `q`. Lọc theo ngành, loại, mã phường, trạng thái duyệt, bbox. Hình học có thể là null. |
| GET `/search/places` | `q=cau giay&kind=all`. Các loại gồm `region` (mặc định), `road`, `poi`, `company`. Định danh dùng cặp kind và id. |
| POST `/locations/analyze` | `{"lng":105.785,"lat":21.025}` trả hai vùng 400 m và 800 m cùng tâm theo đường thẳng. Đường tính theo chiều dài giao vùng. Khoảng cách quán gần nhất tính trong vùng. |
| POST `/survey/count` | Truyền `polygon` dạng GeoJSON Polygon khép kín. Dân số ước tính theo diện tích giao. |
| GET `/survey/summary` | Cỡ mẫu, tỷ lệ theo từng câu, cụm và phân khúc. Hiển thị trạng thái thiếu dữ liệu. |
| POST `/scoring/rank` | Giữ mô hình 4 chỉ số của bản trước. `eligible=false` hoặc `rank=0` hiển thị “Chưa xếp hạng”. Chỉ dùng để đối chiếu. |
| POST `/scoring/screen` | Mô hình 5 chỉ số cho Hà Nội. Truyền study, weights, codes. Dùng eligible_count và total để hiện phạm vi. |

## Xếp hạng theo đợt thu thập

```sh
docker compose exec backend python -m pipelines.screening --export /data/raw/review.csv
docker compose exec backend python -m pipelines.screening --approved /data/raw/review.csv --study hn-pilot-01
```

Giữa hai lệnh, kiểm tra 504 phép đo thuộc 4 lớp của 126 phường/xã. Điền `collected_on` dạng YYYY-MM-DD, `source`, `evidence` cho những dòng có thể xác nhận. Các dòng trống bằng chứng bị bỏ qua. Chỉ duyệt một đợt có cùng quy tắc và thời điểm cho từng lớp. Xử lý cơ sở trùng thực địa và rà soát điểm bán trước khi duyệt. Không dùng 0 để thay chỗ còn thiếu. Khi dữ liệu thay đổi, tạo mã đợt mới.

Trọng số mặc định gồm mật độ dân số 30, cơ sở đang hoạt động có vị trí xác minh 20, km đường phù hợp đi bộ trên mỗi km² 20, mật độ trường, chợ và giao thông công cộng 15, mật độ quán đồ uống 15. Bộ lọc đường trong [screening.py](../backend/pipelines/screening.py) bỏ đường hạn chế, lối vào nhà và lối bãi đỗ. Mức tiếp cận thực địa còn phụ thuộc vỉa hè và rào cản.

Giá trị được chuẩn hóa min–max trên các địa bàn đủ dữ liệu, đồng hạng nhận cùng hạng, chỉ số không biến thiên nhận 50 điểm. Đảo chiều mật độ cạnh tranh. Bộ lọc `codes` áp dụng sau chuẩn hóa. Tổng đóng góp trước làm tròn bằng điểm. Có thể thay trọng số để kiểm tra độ nhạy. Nếu chưa có đợt đã duyệt, gửi `{"weights":{"business":0,"access":0,"anchors":0,"competition":0}}` để so sánh riêng mật độ dân số. Chưa có căn cứ kết luận vị trí kinh doanh tối ưu.

## Kiểm tra trước khi dùng

Chạy Ruff, mypy và pytest trong backend theo README. Chỉ chạy bộ kiểm thử tích hợp với cơ sở dữ liệu test riêng vì fixture tạo lại schema. Kiểm tra lại độ phủ sau mỗi lần nạp. Đối chiếu hồ sơ đã duyệt ngoài thực địa, chi phí thuê và lưu lượng người trước khi ra quyết định.
