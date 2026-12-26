# Thị trường mở rộng · Hà Nội ngày 26/12/2026

## Nạp dữ liệu

Ứng dụng đọc tệp riêng `data/processed/market_expansion.sqlite`. Máy đã có tệp này dùng được ngay sau khi cập nhật mã. Với máy khác trong nhóm được cấp dữ liệu, đặt tệp vào cùng vị trí hoặc dựng lại từ hai gói gốc. Docker Compose đã gắn thư mục `data` vào `/data`. Không cần thay đổi PostGIS hay khóa WeMap.

Để dựng lại, chuẩn bị các đường dẫn sau ở gốc dự án.

- `data/raw/hn_126_danso_2025.geojson`
- `data/exports/hanoi_market_expansion_20261226_1019/`
- `data/exports/hanoi_market_expansion_batch2_20261226_1027/`

Từ thư mục `backend` với môi trường Python của dự án, chạy lệnh đầu để kiểm tra, lệnh thứ hai để xuất tệp và lệnh cuối để kiểm tra API trên cả hai đợt.

```sh
uv run python -m pipelines.market_expansion
uv run python -m pipelines.market_expansion --apply
uv run python -m tests.accept_expansion
```

Nếu dùng Compose với các dịch vụ sẵn có, chạy tại gốc dự án.

```sh
docker compose exec backend python -m pipelines.market_expansion --apply
docker compose exec backend python -m tests.accept_expansion
```

Bản nhập này dành riêng cho hai gói trên. Quy trình kiểm kích thước và SHA-256 theo manifest, kiểm mã bản ghi, giá, phạm vi tọa độ và đối chiếu từng điểm với đúng một xã/phường. Chỉ thay tệp cũ sau khi kiểm tra thành công. Thiếu tệp thì các lớp nền vẫn dùng được.

## Phạm vi dữ liệu

| Lớp | Bản ghi | Có tọa độ |
|---|---:|---:|
| Doanh nghiệp và dịch vụ | 13.249 | 13.249 |
| Ăn uống và đồ uống | 18.310 | 18.310 |
| Bán lẻ và tiện ích | 28.345 | 28.345 |
| Nhà ở | 592 | 592 |
| Tòa nhà văn phòng | 57 | 57 |
| Giáo dục | 5.906 | 5.906 |
| Y tế | 2.347 | 2.347 |
| Giao thông và công cộng | 6.763 | 6.763 |
| Giá chào thuê | 2.277 | 1.537 |
| Giá rao bán | 9.499 | 789 |
| Kinh tế cấp thành phố | 3 | 0 |
| Địa chỉ tham khảo | 28.100 | 28.100 |
| **Tổng cộng** | **115.448** | **105.995** |

Số liệu là bản ghi được gói nguồn đánh dấu `NEW_UNIQUE`. Một nơi có thể xuất hiện ở nhiều lớp, nhất là địa chỉ được tách từ điểm kinh doanh. Không dùng tổng bản ghi làm số cửa hàng, pháp nhân hoặc số tọa độ phân biệt. Các điểm cùng vị trí có thể dùng chung một ghim.

- Đợt 1 có 80.416 bản ghi, đợt 2 có 35.032. Tất cả giữ `verified=false`. Điểm tin cậy do nguồn hoặc quy trình thu thập cung cấp. Mức 0,80 không phải xác suất đúng địa chỉ.
- Loại khỏi lớp hiển thị 143 bản ghi thuộc lớp khác, 1.241 bổ sung thuộc tính, 2.929 nghi trùng và 1.049 bị loại. Dữ liệu chi tiết vẫn ở hai gói gốc.
- 22 đề xuất vị trí cho 21 hồ sơ cũ chỉ dùng để đối chiếu. Một địa chỉ bị cảnh báo xa địa bàn. Kiểm tra tên, vị trí và căn cứ trong `15_quality_reports/company_address_matches.csv` của đợt tương ứng trước khi duyệt. Không gán tự động.
- Có 9.450 tin thiếu cặp tọa độ, kể cả 3 tin chỉ có một thành phần. Không nội suy tâm phường. Giữ riêng giá thuê USD/m²/tháng, VND/tháng và giá bán VND. Tên địa bàn cũ trong tin chưa định vị không dùng để lọc xã/phường.
- Các chỉ tiêu kinh tế chỉ ở cấp Hà Nội. Không phân bổ theo phường. Ảnh hưởng tới nhu cầu và cạnh tranh cần được đánh giá riêng trước khi thay đổi mô hình.

## API và giao diện

- `GET /api/v1/expansion/summary` trả trạng thái, số liệu hai gói, danh sách lớp, địa bàn, nguồn và đề xuất chờ duyệt. Nếu chưa nạp, API trả `available=false`.
- `GET /api/v1/expansion?layer=business&ward=00166&min_score=0.9&limit=25&offset=0` trả danh sách. Lấy khóa lớp từ `layers[].key`. Hỗ trợ `batch=1|2`, `q` không phân biệt dấu và lọc chính xác `record_id`. Khi tìm toàn thành phố, bỏ tham số `ward`.
- `GET /api/v1/expansion?layer=food&bbox=105.77,21.01,105.84,21.07` lấy dữ liệu trong khung nhìn theo thứ tự tây, nam, đông, bắc. Trên 300 điểm, API trả số lượng và tâm cụm để phóng to. Tâm cụm không được dùng làm vị trí thực tế. Không dùng bbox, điểm tin cậy hoặc mã phường với `economy`.
- Tại [trang Phân tích](http://127.0.0.1:8080/studio#expansion), bấm tên bản ghi để xem nguồn và thông tin. **Xem bản đồ** luôn mở nền nội bộ. Lớp mở rộng cũng hoạt động trên SDK WeMap khi người dùng mở bản đồ có cấu hình SDK.

## Nguồn và phạm vi sử dụng

Dùng trong nghiên cứu nội bộ. Từng bản ghi có mã nguồn, tên nguồn, mốc dữ liệu và nhãn giấy phép. Tra cứu `15_quality_reports/source_registry.csv` và tệp nguồn tương ứng bằng mã bản ghi để biết chi tiết. Nguồn gồm Overture Maps, © OpenStreetMap contributors qua Geofabrik (ODbL 1.0), nguồn tin bất động sản và chỉ tiêu kinh tế. Một số nguồn tin rao ghi giới hạn nội bộ, phi thương mại hoặc cần xác minh điều khoản. Không đưa SQLite, dữ liệu xuất hoặc khóa lên Git. Rà quyền từng nguồn trước khi triển khai công khai.
