## Làm gì

<!-- Mô tả ngắn thay đổi. Ghi mục tương ứng trong PLAN.md, ví dụ "3.4 API prototype v0". -->

## Kiểm thử thế nào

<!-- Lệnh đã chạy, ảnh chụp màn hình nếu đổi giao diện. -->

- [ ] `make test` (hoặc CI) chạy qua
- [ ] Đổi schema thì có file migration mới trong `alembic/versions/`
- [ ] Không commit `.env`, token hay dữ liệu trong `data/raw/`, `data/processed/`
- [ ] Số liệu đưa vào báo cáo có bằng chứng (ảnh chụp, kết quả chạy thật)
