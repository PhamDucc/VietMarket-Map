# Phiếu đi thực địa

> Không bắt buộc. Nhóm không đi được thì dùng [đối chiếu trực tuyến](doi-chieu-truc-tuyen.md).

Phiếu Excel nằm ở `data/exports/thuc_dia/` (không lên Git, gửi riêng cho người đi). Đây là kiểm tra dữ liệu, không phải khảo sát khách hàng.

## Kiểm tra 30 quán cà phê ở phường Cầu Giấy

Tệp `phieu_30_quan_cau_giay.xlsx`: 15 quán từ OpenStreetMap, 15 quán từ Overture Maps, chọn ngẫu nhiên và xếp theo thứ tự gần nhau. Trang **Hướng dẫn** trong tệp ghi cách điền.

```sh
docker compose exec backend python -m pipelines.field_check form           # tạo phiếu, khi chưa có tệp
docker compose exec backend python -m pipelines.field_check load           # kiểm tra phiếu đã điền
docker compose exec backend python -m pipelines.field_check load --apply   # ghi vào hệ thống
```

- Quán OSM ghi "Còn mở - đúng chỗ" được đánh dấu đã xác minh trong bảng `pois`. Kết quả cả phiếu lưu ở `data/processed/field_check.json`.
- Báo cáo ghi riêng từng nguồn, dạng "x/15 quán còn mở, đúng chỗ". Mẫu nhỏ, không suy ra cho cả Hà Nội.
- Quán đã đóng hoặc không tìm thấy cũng phải ghi: đó là bằng chứng về giới hạn của dữ liệu mở.
