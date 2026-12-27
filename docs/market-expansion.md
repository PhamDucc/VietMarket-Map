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

## Dùng gói VietMarket-Hanoi-10329 của nhóm

Gói có sẵn 26 tệp trong `raw/`, `processed/`, `exports/hanoi/`. Đây là bản chuẩn: 19.468 hồ sơ công ty, 10.329 có mốc, 51 đã duyệt, 69.543 điểm kinh doanh và 7.601 điểm cà phê sau gộp.

1. Đặt `COVERAGE_AUTO_SYNC=0` trong `.env` rồi `docker compose up -d backend`, để backend không tự dựng lại các tệp của gói.
2. Chép thư mục `data/` của gói vào `data/` của dự án.
3. Nạp lại các bảng công ty: chạy từ lệnh `pipelines.companies` đến `pipelines.secondary` trong [research-hanoi.md](research-hanoi.md#tái-lập-và-nghiệm-thu).
4. Chạy `pipelines.cafe_evidence --apply`, rồi kiểm tra bằng `tests.accept_hanoi` và `tests.accept_expansion`.

Không đưa gói lên Git.

## Dựng từ dữ liệu mở khi không có gói của nhóm

Máy không có hai gói trên vẫn dựng được danh mục từ Overture Maps, bản phát hành 2026-12-16. Chạy từ thư mục gốc dự án, theo đúng thứ tự:

```sh
docker run --rm -v "$PWD/data:/data" -v "$PWD/tools/business:/t:ro" python:3.12-slim \
  sh -c "pip install -q overturemaps==2.2.0 duckdb && python /t/overture_fetch.py /data/raw/overture_hanoi.jsonl.gz"
docker run --rm -v "$PWD:/w" python:3.12-slim python /w/tools/business/extra_fetch.py
docker compose exec backend python -m pipelines.open_market --apply
docker compose exec backend python -m pipelines.coverage_sync --provision
docker compose exec backend python -m pipelines.outlet_index
docker compose exec backend python -m pipelines.alley_audit --apply
docker compose exec backend python -m pipelines.coffee_sync
docker compose exec backend python -m pipelines.cafe_evidence --apply
docker compose exec backend python -m pipelines.province_population --apply
```

Trên Git Bash của Windows, đặt `MSYS_NO_PATHCONV=1` trước lệnh `docker run`. Lệnh tải lấy bản phát hành mới nhất nên số liệu có thể khác bảng dưới.

| Lớp (dữ liệu mở, nạp 27/12/2026) | Bản ghi |
|---|---:|
| Ăn uống và đồ uống | 23.824 |
| Bán lẻ và tiện ích | 35.413 |
| Doanh nghiệp và dịch vụ | 24.709 |
| Giáo dục | 7.756 |
| Y tế | 2.890 |
| Giao thông và công cộng | 1.656 |
| **Tổng cộng** | **96.248** |

- Thêm 703 cửa hàng, bưu điện, điểm ngân hàng từ website chính hãng (AllThePlaces); 1.322 điểm khác đã có trong Overture nên không thêm lại. Các điểm này không có điểm tin cậy.
- Từ 408.723 điểm trong khung chữ nhật, giữ điểm có độ tin cậy từ 0,7, trong 126 xã/phường và thuộc ngành cần dùng. Bỏ điểm đã đóng, tọa độ có hơn 10 cơ sở trùng khít (vị trí mặc định) và bản ghi cùng tên cách nhau dưới 60 m.
- Không tải điện thoại, email, mạng xã hội, trang web. Số điện thoại, email lẫn trong tên hoặc địa chỉ được ẩn.
- **Khác gói của nhóm:** không có giá thuê, giá bán, nhà ở, chỉ tiêu kinh tế và địa chỉ tham khảo. Các số trong phần dưới là của gói nhóm. Lệnh không ghi đè nếu máy đã có gói đó.
- Kết quả đi kèm: 9.205 hồ sơ công ty có mốc (1.313 mốc đề xuất mới, chưa xác minh); 92.457 điểm kinh doanh sau gộp; 9.016 điểm cà phê sau gộp.
- Giấy phép theo từng bản ghi: CDLA-Permissive-2.0, CC0-1.0 hoặc Apache-2.0.

## Phạm vi dữ liệu

Bảng này mô tả hai gói thu thập của nhóm.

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
