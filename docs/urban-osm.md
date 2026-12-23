# Bổ sung vị trí doanh nghiệp tại các phường Hà Nội bằng OSM

Quy trình chạy ngoại tuyến với Python của dự án và Shapely. Dùng bộ dữ liệu đã nạp theo [hướng dẫn Hà Nội](research-hanoi.md). Không cần khóa hay kết nối WeMap.

## Tạo hai lớp dữ liệu

Chạy từ thư mục gốc của dự án. Chọn đường dẫn đầu ra chưa tồn tại. Các tệp nguồn được giữ nguyên.

```sh
python tools/business/urban_export.py data/exports/hanoi data/raw data/exports/urban-review --holdout
python -m unittest discover -s tools/business -p "test_urban*.py"
```

Đầu vào gồm danh bạ, bản đồ cơ sở, lớp mở rộng và cùng một bản chụp OSM Hà Nội. Giữ đủ các tệp `hanoi_addresses.jsonl.gz`, `hanoi_landmarks.jsonl.gz`, `hanoi_roads.jsonl.gz`, `hanoi_historic_wards.json` và `hn_126_danso_2025.geojson`. Công cụ đối chiếu mã hồ sơ, tên, địa chỉ và mã đăng ký giữa các lớp trước khi tạo đầu ra. Dùng bộ mới khi đổi nguồn OSM. Không trộn các lần trích xuất.

- Hồ sơ được xét cần có địa chỉ, chưa có điểm và có duy nhất một ranh phường cũ phù hợp tên. Điểm phải thuộc một phường hiện hành. Hồ sơ chờ duyệt, bị che trùng hoặc đã có điểm được giữ nguyên.
- Lớp C dùng số nhà, phố hoặc tòa nhà có tên và ngữ cảnh khớp. Tên tòa nhà được đối chiếu lại với đối tượng OSM. Điểm tòa nhà có thể dùng chung cho nhiều cơ sở. Không suy ra tầng hay gian hàng.
- Lớp E yêu cầu hai mốc OSM cùng chẵn lẻ trên cùng phố, có thể gồm giao điểm ngõ được đánh số. Không sử dụng một đầu ngõ làm vị trí doanh nghiệp. Từ chối ngoại suy, mốc trùng, đoạn vượt 200 m, đoạn qua ranh và đoạn cắt góc đường vượt ngưỡng. Giữ tuyến đường gốc khi ẩn lớp E.
- Tùy chọn `--holdout` lần lượt giấu một số nhà OSM có đúng một đối tượng, bỏ các số đã có mốc ngõ trùng, rồi dự đoán trong phường hiện hành đã biết. Chỉ số sai số chỉ tính trên các lần trả về điểm. Đây là kiểm tra nội bộ OSM. Các địa chỉ doanh nghiệp chưa được xác minh ngoài thực địa.
- Ghi công © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. Không đưa gói dữ liệu nội bộ vào Git.

## Nạp thử

Sao lưu hai tệp đang dùng và cơ sở dữ liệu trước khi nâng cấp. Từ thư mục gốc, chạy trên bản PostGIS thử nghiệm có cùng danh bạ và migration 0010. Dừng nếu bất kỳ lệnh nào báo lỗi.

```sh
docker compose exec backend python -m pipelines.company_map /data/exports/urban-review/company_map.jsonl.gz --apply
docker compose exec backend python -m pipelines.company_map /data/exports/urban-review/company_extension.jsonl.gz --extension --apply
docker compose exec backend python -m tests.accept_hanoi
```

Sau khi đối chiếu, thay cả hai tệp cùng tên trong `data/exports/hanoi` bằng đầu ra đã kiểm tra. Nếu cần khôi phục, nạp lại cả hai tệp cũ. Mỗi lần nạp dùng một giao dịch riêng. Lớp E phải được nạp đầy đủ vì lệnh thay toàn bộ lớp.

Kiểm tra `GET /api/v1/companies/map/coverage?include_extended=true`. Phân biệt `summary.default_sites` với `summary.address_sites` và `summary.address_positions`. Khi dùng `/api/v1/companies/map`, chọn rõ các lớp C và E nếu người xem muốn xem điểm tham khảo và ước lượng. Giữ V, A, B làm mặc định.
