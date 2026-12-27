# Tạo dự án VietMarket Map trên Vercel

Dành cho **chủ repo GitHub**. Vercel chỉ cho chủ repo cá nhân tạo dự án từ repo đó, cộng tác viên không làm thay được.

Bạn sẽ tạo hai dự án và một kho tệp, rồi trao đổi vài giá trị với người giữ dữ liệu của nhóm. Người giữ dữ liệu lo phần database và tải tệp lên, theo [deploy-vercel.md](deploy-vercel.md). Bạn không cần cài Docker hay có dữ liệu trên máy.

## Trước khi bắt đầu

Mã đã sẵn sàng trên nhánh `main` (PR #13, CI đạt ngày 27/12/2026). Bạn không cần sửa hay gộp gì thêm.

- [ ] **Giữ repo ở chế độ công khai** như hiện nay. Chuyển sang riêng tư thì gói miễn phí (Hobby) chỉ triển khai commit của chính bạn, commit của thành viên khác sẽ bị chặn.
- [ ] Đọc [điều khoản Vercel](https://vercel.com/legal/terms) xem gói Hobby có cho dùng với trang bán gói dịch vụ không. Trang của nhóm có bán gói Pro, dù chỉ thanh toán thử.
- [ ] Có tài khoản [Vercel](https://vercel.com/signup), đăng nhập bằng GitHub.

Tạo sẵn **khóa nội bộ**, dùng cho cả hai dự án. Trên máy có Python, chạy:

```
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

**Khóa, token và địa chỉ database là bí mật.** Chỉ dán vào trang Vercel. Khi cần đưa cho nhau thì đưa trực tiếp hoặc nhắn riêng rồi xóa; không gửi vào nhóm chat, không ghi vào Git.

## Bước 1. Dự án backend

1. Trên Vercel bấm **Create New → Project**.
2. Ở **Import Git Repository**, bấm **Import** cạnh `VietMarket-Map`. Không thấy repo thì bấm **Adjust GitHub App Permissions**; nên chọn **Only select repositories** và chỉ chọn repo này.
3. Đặt tên dự án: `vietmarketmap-api`.
4. Cạnh **Root Directory** bấm **Edit**, chọn `backend`. Nhánh triển khai là `main`; các ô khác giữ nguyên.
5. Thêm biến môi trường:

| Tên | Giá trị |
| --- | --- |
| `INTERNAL_API_KEY` | Khóa nội bộ vừa tạo |
| `DB_POOL_MAX` | `2` |
| `PUBLIC_URL` | `https://vietmarketmap.vercel.app` |

6. Bấm **Deploy**.
7. Vào **Settings → Environment Variables**, bảo đảm ô **Enable access to System Environment Variables** đang được tích. Nếu vừa phải tích thì triển khai lại (xem bước 5).

**Kiểm tra:** mở `<địa chỉ backend>/health`. Thấy dòng `Chỉ nhận yêu cầu từ trang web.` là **đúng**: backend đã chạy và đang chặn người ngoài. Nếu hiện trang đăng nhập Vercel hoặc lỗi 500 thì xem mục "Khi gặp lỗi".

## Bước 2. Kho tệp

1. Trong dự án `vietmarketmap-api`, mở **Storage → Create Storage → Blob → Continue**.
2. Chọn quyền truy cập **Private** và vùng **Singapore (`sin1`)**. Hai mục này không đổi lại được.
3. Đặt tên: `vietmarketmap-data`.
4. Khi nối kho với dự án (tab **Projects → Connect to Project**), chọn `vietmarketmap-api` và **tích ô "Add a read-write token env var to this connection"**. Bỏ sót ô này thì backend không đọc được dữ liệu.

**Kiểm tra:** trong **Settings → Environment Variables** của backend có `BLOB_STORE_ID` và `BLOB_READ_WRITE_TOKEN`.

## Bước 3. Dự án giao diện

Làm lại bước 1 với cùng repo, khác ở chỗ:

- Tên dự án: `vietmarketmap`. Tên này quyết định link của trang.
- Root Directory: `frontend`.
- Biến môi trường:

| Tên | Giá trị |
| --- | --- |
| `BACKEND_URL` | Địa chỉ của dự án backend, ví dụ `https://vietmarketmap-api.vercel.app`, không có dấu `/` ở cuối |
| `INTERNAL_API_KEY` | **Cùng khóa** với backend |
| `BACKEND_TIMEOUT` | `55` |
| `WEMAP_ACCESS_TOKEN` | Token WeMap của nhóm |
| `CONTACT_EMAIL` | Email chung của nhóm, sẽ hiện công khai |

Xem link thật ở trang tổng quan của dự án, mục **Domains**. Nếu không phải `https://vietmarketmap.vercel.app` (tên đã có người dùng), sửa `PUBLIC_URL` của backend theo link thật.

Lúc này trang báo lỗi kết nối dữ liệu là bình thường, vì chưa có database.

## Bước 4. Trao đổi với người giữ dữ liệu

| Bạn đưa | Để làm gì |
| --- | --- |
| Link của trang | Đăng ký với WeMap và VNPay |
| `BLOB_STORE_ID` và `BLOB_READ_WRITE_TOKEN` | Tải gói dữ liệu lên kho |

| Bạn nhận | Dán vào biến nào của **backend** |
| --- | --- |
| Địa chỉ database Neon, loại **có `-pooler`** | `DATABASE_URL` |
| Địa chỉ kho kèm phiên bản, dạng `https://<mã kho>.private.blob.vercel-storage.com/<phiên bản>` | `DATA_STORE_URL` |
| Hai khóa VNPay sandbox | `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET` |

Thêm ở **Settings → Environment Variables → Add New**: chọn môi trường **Production**; với khóa, token và địa chỉ database thì chọn **Type** là **Secret**.

## Bước 5. Triển khai lại

Biến môi trường chỉ có tác dụng ở lần triển khai mới. Trong dự án backend: **Deployments →** dấu ba chấm ở bản mới nhất **→ Redeploy**. Sửa biến ở dự án nào thì triển khai lại dự án đó.

## Bước 6. Kiểm tra

Mở link bằng cửa sổ ẩn danh, chưa đăng nhập Vercel:

- [ ] Trang mở được, bản đồ WeMap hiện đủ nền.
- [ ] Bấm một phường thì hồ sơ hiện ra; tab Xếp hạng có danh sách.
- [ ] Trang Phân tích (Studio) có số liệu.
- [ ] `<địa chỉ backend>/health` vẫn bị từ chối.
- [ ] Mở được trên điện thoại bằng 4G.

**Chưa gửi link cho người ngoài nhóm** cho đến khi trang `/privacy` ghi rõ Vercel và Neon là nơi lưu dữ liệu. Nhóm sẽ sửa phần này trong mã.

## Khi gặp lỗi

| Hiện tượng | Cách xử lý |
| --- | --- |
| Không thấy repo khi Import | Kiểm tra đang đăng nhập đúng tài khoản GitHub chủ repo, và Vercel đã được cấp quyền với repo này |
| Build lỗi, không tìm thấy ứng dụng | Root Directory phải là `backend` hoặc `frontend`: **Settings → Build and Deployment** |
| Triển khai bị chặn vì người viết commit | Repo đã chuyển sang riêng tư. Để công khai trở lại, hoặc bạn tự Merge PR rồi triển khai lại |
| Link hiện trang đăng nhập Vercel | **Settings → Deployment Protection**: để Standard Protection hoặc tắt, không chọn All Deployments. Làm ở cả hai dự án |
| Backend báo "Máy chủ chưa đặt khóa nội bộ" | Thiếu `INTERNAL_API_KEY` ở backend, hoặc chưa triển khai lại |
| Trang báo "chưa kết nối được với máy chủ dữ liệu" | `INTERNAL_API_KEY` ở hai dự án khác nhau |
| Trang mở được nhưng thiếu số liệu, lỗi 503 | Kiểm tra `DATA_STORE_URL` (có phiên bản ở cuối) và `BLOB_READ_WRITE_TOKEN` |
| Lỗi khác | Mở **Logs** của dự án backend, chụp dòng lỗi gửi nhóm. **Che khóa và địa chỉ database trước khi chụp** |

Các bước lấy từ tài liệu Vercel ngày 27/12/2026: [tạo nhiều dự án từ một repo](https://vercel.com/docs/monorepos), [quyền GitHub](https://vercel.com/docs/git/vercel-for-github), [biến môi trường](https://vercel.com/docs/environment-variables/managing-environment-variables), [kho riêng tư](https://vercel.com/docs/vercel-blob/private-storage). Nhóm chưa làm thử trên trang thật nên tên nút có thể khác đôi chút.
