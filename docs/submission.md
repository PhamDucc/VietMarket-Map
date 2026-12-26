# VietMarket Map • Hướng dẫn chạy bản Hà Nội

Giải nén **VietMarket-Hanoi.zip** vào thư mục riêng. Dùng Docker Desktop ở chế độ Linux containers với Compose v2 hỗ trợ `--wait`. Lần dựng đầu cần Internet để lấy image và các gói phụ thuộc nếu máy chưa có sẵn. Mở terminal tại thư mục chứa compose.submit.yml, chạy

```sh
docker compose -f compose.submit.yml up -d --build --wait
```

Đợi cả ba dịch vụ báo Healthy. Lần đầu hệ thống tự tạo PostGIS riêng và chạy 9 bước. Không cần chép khóa, tạo .env hoặc nhập dữ liệu bằng tay. Bản Git chỉ chứa mã. Gói riêng có thêm data và HTMX 2.0.4 kèm giấy phép Zero-Clause BSD. Giữ riêng gói dữ liệu, kiểm tra quyền từng nguồn trước khi chia sẻ hoặc công bố.

## Demo trong 3 phút

1. [Bản đồ](http://127.0.0.1:18080/?map=local). Chọn cấp tỉnh để xem 34 đơn vị, chuyển về 126 xã/phường Hà Nội. Tìm Cầu Giấy, mở hồ sơ và đối chiếu dân số. Phóng to, chọn đường ngõ và POI. Các đoạn cắt qua biên có thể thuộc nhiều khung nhìn.
2. Danh bạ gốc có 8.081 hồ sơ biểu diễn tại 4.214 vị trí. Thử lọc 51 hồ sơ đã duyệt. [Độ phủ kết hợp](http://127.0.0.1:18080/?map=local&companies=off&layer=coverage) chọn một mốc mỗi hồ sơ, gồm 304 đề xuất bổ sung, tổng 8.385 hồ sơ tại 4.155 cặp tọa độ. [Điểm kinh doanh](http://127.0.0.1:18080/?map=local&companies=off&layer=outlets) có 67.599 quan sát ở 61.452 cặp tọa độ. Không cộng các lớp.
3. [Nhu cầu và giá](http://127.0.0.1:18080/studio#demand). Đọc nguồn, giả thuyết nhóm khách, giá niêm yết và cảnh báo trùng. Chọn Cầu Giấy. Lọc tối đa 3 quán ngoài mẫu chuỗi mỗi ô và trường trong 400 m, xem điểm hút khách, lưu phương án và mở PDF. Vùng bán kính khác với vùng theo mạng đường.
4. [Studio](http://127.0.0.1:18080/studio). Chọn hai địa bàn để so sánh cạnh tranh. Mở Mặt bằng, đặt tên và lưu trước khi xem kết quả. Xuất PDF hoặc Excel. Phương án và theo dõi chỉ lưu trên trình duyệt hiện tại.

## Giới hạn và khắc phục

- Bản chấm dùng bản đồ nội bộ, không gọi WeMap. Mã tích hợp SDK ở bản phát triển. Kiểm thử SDK với nền nội bộ không xác nhận quyền đọc nền trực tuyến. Lần thử trước gặp HTTP 403, cần chủ khóa xác nhận quyền và nguồn truy cập. Vẽ đa giác tự do cần SDK. Không nhúng khóa vào tài liệu.
- Không phát phiếu, không có dữ liệu doanh thu thực. Không suy rộng kết quả Hà Nội cho cả nước. [Phương pháp và nguồn](coffee-study.md) · [Thao tác chi tiết](user-guide.md) · [Mô hình kinh doanh](business-model.md).
- Nếu lỗi, chạy `docker compose -f compose.submit.yml logs --tail 40 backend` và `docker compose -f compose.submit.yml ps`. Đảm bảo không có dịch vụ khác dùng 18080. Nếu thiếu tệp, giải nén lại đúng bản rồi chạy lại. Dừng bằng `docker compose -f compose.submit.yml stop`. Dữ liệu vẫn giữ trong volume riêng. Không thay bộ nguồn giữa chừng. Khi thử một bộ khác, dừng bản hiện hành và dùng tên dự án Compose mới với -p.
- Kiểm chứng trong container bằng `docker compose -f compose.submit.yml exec backend python -m tests.accept_hanoi`. Thay accept_hanoi bằng accept_coverage, accept_outlets, accept_expansion hoặc accept_coffee để kiểm tra từng lớp.
