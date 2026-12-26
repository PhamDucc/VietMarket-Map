# Kiểm tra dữ liệu Hà Nội · Anh/138–143

## Dữ liệu doanh nghiệp

Đơn vị đếm là mã hồ sơ của một địa điểm. Nhiều doanh nghiệp có thể chung một tòa nhà, số nhà hoặc mốc đường. Báo cáo tách số hồ sơ, số cặp tọa độ và trạng thái xác minh.

| Chỉ tiêu | Anh/137 | Anh/143 |
|---|---:|---:|
| Hồ sơ trong danh bạ | 19.468 | 19.468 |
| Có mốc hiển thị | 8.331 | 8.385 |
| Cặp tọa độ phân biệt | 4.137 | 4.155 |
| Địa chỉ đã duyệt | 51 | 51 |
| Đề xuất thay mốc cho hồ sơ sẵn có | 180 | 180 |

**Đối chiếu 1.162 hồ sơ ban đầu** bằng các nguồn đã tải trên máy, gồm OpenStreetMap và Overture Maps. Không gọi dịch vụ tra địa chỉ. Không sửa hồ sơ đăng ký hoặc đẩy đề xuất vào số liệu doanh nghiệp đã xác minh.

| Kết quả | Số lượng | Cách xử lý |
|---|---:|---|
| Bản ghi lặp | 838 | Cùng tên và địa chỉ chuẩn hóa, nhóm liên kết đầy đủ, không có mã đăng ký xung đột và chỉ có một đại diện. 44 trỏ tới hồ sơ có mốc, 794 trỏ tới đại diện chưa có mốc. Không nhân điểm. |
| Đề xuất | 55 | 21 vị trí tại 16 xã/phường, trong đó 18 vị trí mới so với bản trước. Lấy mốc nhà OSM. Không lấy trung bình tọa độ. |
| Chờ duyệt | 269 | 221 hồ sơ còn nhiều vị trí, 31 ca nghi lặp, 16 ca liên quan tòa nhà và 1 xung đột với mốc đã có. |

Ngoài 1.162 hồ sơ này, kiểm tra lại mốc cũ HN-117469 phát hiện hai số nhà trên hai đường của cùng tòa nhà. Đã rút một mốc đề xuất trong khi chờ đối chiếu. Bảng quyết định hiện có 1.163 dòng, trong đó 270 chờ duyệt. Tăng ròng 54 hồ sơ. Tổng 8.385 gồm 8.081 mốc gốc và 304 mốc bổ sung. Vẫn còn 11.083 hồ sơ không có mốc riêng, bao gồm các bản ghi lặp. Không suy từ 270 ca đang xét rằng mọi hồ sơ khác đã có tọa độ.

**Điều kiện thêm mốc** gồm địa chỉ khớp số nhà, ngõ, ngách và đường, địa bàn phù hợp và có một cặp OSM–Overture cách nhau từ 0,1 đến 25 m với điểm nguồn Overture tối thiểu 0,8. Bỏ qua các cụm hỗ trợ xung đột và mốc trái với dữ liệu đối chiếu trước. Nguồn có thể dùng chung dữ liệu gốc. Điểm quy tắc 0,76 không phải xác suất doanh nghiệp còn hoạt động tại địa chỉ. Giữ nhãn chưa xác minh và ghi nguồn khi xuất bản đồ.

## API và kiểm tra giao diện

- `GET /api/v1/expansion/summary` có `coverage.review`, `coverage.wards`, `coverage.views`, `alleys` nếu đã cài bảng ngõ và `coverage.sync` sau lần đồng bộ. Dùng `coverage.display` cho số hồ sơ và `coverage.positions` cho vị trí phân biệt.
- `GET /api/v1/expansion?layer=consensus` lọc riêng 55 đề xuất. `additional` đã bao gồm lớp này. `coverage` gồm lớp gốc và bổ sung. Khi có cụm, số hiển thị bằng tổng `count` của các cụm cộng số điểm rời. Không cộng `refinement`.
- `POST /api/v1/scoring/rank` trả `stability`. Thử trọng số gốc, sau đó tăng hoặc giảm tương đối 20% mỗi lần với một chỉ tiêu có hiệu lực. Đọc `eligible`, `top_k`, `stable_count`, `scenarios` và `rows[].best/worst/top_hits`. Số liệu lọc theo mã vẫn dựa vào thứ hạng toàn tập.
- `/wemap-check` chỉ hiển thị tình trạng định dạng khóa trình duyệt và địa chỉ trang. Không đưa khóa vào URL hoặc file bàn giao. Kiểm thử bằng SDK cục bộ và phản hồi giả 403 đã giữ được lớp `consensus` với ngưỡng 0,75. Quyền kiểu nền, tile và hạn mức thật cần chủ khóa xác nhận. Không tự thử lại khi gặp lỗi.

## Xếp hạng và đường ngõ

Với ma trận Hà Nội 126 địa bàn, 55 địa bàn chưa có quan sát dương về quán cà phê. Để tránh coi thiếu dữ liệu là không có cạnh tranh, chỉ xếp hạng 71 địa bàn đủ chỉ tiêu. Chưa có dữ liệu nhu cầu trực tiếp. Bảy kịch bản dùng quy mô, tiếp cận và cạnh tranh. Hà Đông, Nghĩa Đô, Bạch Mai và Tương Mai luôn thuộc nhóm năm địa bàn đứng đầu. Cửa Nam vào nhóm 5/7 lần, Kim Liên 2/7. Đó là độ nhạy với giả định trọng số, chưa đo sức mua thực tế. Máy chủ có dữ liệu khác có thể trả kết quả khác.

10 xã không có ngõ được đặt tên trong ma trận đều có đường gắn `service=alley`. Có 317 mã đường trong lớp dự án và 324 trong tệp PBF đối chiếu. Chênh 7 mã tại Tiến Thắng. Giữ các mã này trong bảng kiểm tra, chưa nạp vào mạng đường PostGIS. Không dùng đường dân cư thiếu tên để tự đặt tên ngõ. Nguồn © OpenStreetMap contributors, ODbL. Tên, giấy phép và thời điểm quan sát của từng nguồn thị trường nằm trong gói dữ liệu.

## Dựng lại trên máy có dữ liệu gốc

Gói ZIP đủ để xem và kiểm tra các lớp bổ sung trong dự án đã cài đặt. Giữ dữ liệu nguồn và khóa ngoài Git. Từ thư mục backend, dùng môi trường Python của dự án.

```sh
python -m tests.accept_expansion
python -m tests.accept_coverage
python -m pipelines.weight_audit
python -m pipelines.alley_audit --apply
```

Lệnh cuối tạo bảng từ lớp đường và ma trận tại máy. Để kèm đối chiếu thứ hai, thêm `--pbf <duong-dan-tep.osm.pbf>` trong môi trường có thư viện tùy chọn `osmium`. Nếu chỉ có ZIP, giữ nguyên bảng đã kèm theo.

**Đồng bộ PostGIS** chạy trong backend mỗi 120 giây khi có sẵn hai tệp SQLite và các tệp nguồn trong `data/raw/` gồm `hanoi_roads.jsonl.gz`, `hanoi_addresses.jsonl.gz`, `hanoi_landmarks.jsonl.gz`, `hanoi_historic_wards.json`, `hn_126_danso_2025.geojson`. Để chạy ngay một lượt, dùng `python -m pipelines.coverage_sync` trong môi trường backend trỏ đúng PostGIS. Có thể tắt tác vụ nền bằng cấu hình cục bộ `COVERAGE_AUTO_SYNC=0`. Không gửi cấu hình hoặc khóa lên Git.

| Trạng thái | Ý nghĩa |
|---|---|
| unprovisioned | Thiếu gói đầu vào. Vẫn dùng bản chụp hiện có. |
| unchanged | Dữ liệu đầu vào không đổi. Không dựng lại. |
| busy, superseded, cancelled | Đang có tác vụ khác, nguồn thay đổi giữa chừng hoặc máy chủ đang tắt. Chờ lần kế tiếp. |
| published | Đã kiểm tra và thay tệp nguyên tử. Tải lại trang. |

Đồng bộ đọc PostGIS ở chế độ chỉ đọc. Tác vụ kiểm tra lại nguồn trước khi thay SQLite và giữ tệp cũ nếu mất mã đã duyệt, tổng danh bạ, số mốc gốc hoặc tổng hiển thị giảm quá 10%, hay tệp mới lỗi. Khi thay đổi đã duyệt là chủ đích, quản trị viên cần đối chiếu riêng trước khi thay gói gốc. Không dùng lệnh dựng lại từ CSV cũ để ghi đè dữ liệu đang đồng bộ. Bản sao lưu cũ chỉ giữ tại máy triển khai.
