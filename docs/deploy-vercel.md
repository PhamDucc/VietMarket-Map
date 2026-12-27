# Đưa VietMarket Map lên Vercel

Mã đã sẵn sàng và đã thử trên máy trong điều kiện giống Vercel (ổ đĩa chỉ đọc, không có `data/`, database qua PgBouncer, tệp lấy từ kho HTTPS). **Chưa thử trên Vercel và Neon thật.**

| Phần | Nơi chạy | Tên đề xuất |
| --- | --- | --- |
| `frontend/` | Dự án Vercel | `vietmarketmap` → `https://vietmarketmap.vercel.app` nếu tên còn trống |
| `backend/` | Dự án Vercel thứ hai, cùng repo | `vietmarketmap-api` |
| Database | Neon, vùng Singapore | `vietmarketmap` |
| Tệp dữ liệu | Vercel Blob riêng tư, vùng `sin1` | `vietmarketmap-data` |

## Trước khi bắt đầu

- **Chủ repo** tạo hai dự án và kho tệp theo [tao-du-an-vercel.md](tao-du-an-vercel.md). Người giữ dữ liệu làm mục 1 và 2 dưới đây.
- Đọc điều khoản gói Hobby xem có cho dùng với sản phẩm bán gói dịch vụ không.
- Nhóm quyết định có đưa **danh bạ công ty** và các lớp thị trường lên mạng không. Kho tệp để riêng tư, nhưng trang web hiện các dữ liệu này cho mọi người xem. Không đưa thì xem mục "Bỏ danh bạ công ty".
- Mật khẩu, khóa, địa chỉ database chỉ nhập vào trang Vercel hoặc terminal của mình. Không gửi qua chat, không ghi vào Git.

Các lệnh dưới đây dùng PowerShell, chạy ở thư mục gốc của dự án, khi Docker đang bật.

## 1. Database trên Neon

1. Tạo dự án ở vùng `aws-ap-southeast-1`, PostgreSQL 17 (PostGIS 3.5; bản trên máy là 3.4, còn PostgreSQL 16 của Neon chỉ có PostGIS 3.3).
2. Neon cho hai địa chỉ. **Địa chỉ trực tiếp** (không có `-pooler`) dùng để nạp dữ liệu:

```powershell
$env:NEON = Read-Host "Dán địa chỉ trực tiếp"
docker compose exec -T -e DATABASE_URL=$env:NEON backend alembic upgrade head
```

3. Chép dữ liệu, bỏ tài khoản, đơn hàng và dự án trên máy:

```powershell
docker compose exec -T db pg_dump -U vmm -d vmm --schema=public --data-only -Fc -f /tmp/neon.dump --exclude-table=alembic_version --exclude-table=spatial_ref_sys --exclude-table=users --exclude-table=user_sessions --exclude-table=subscriptions --exclude-table=feature_usage --exclude-table=auth_attempts --exclude-table=payments --exclude-table=projects
docker compose exec -T db pg_restore -d $env:NEON --data-only --single-transaction --exit-on-error /tmp/neon.dump
docker compose exec -T db psql $env:NEON -c "REFRESH MATERIALIZED VIEW area_stats" -c "ANALYZE"
docker compose exec -T db rm /tmp/neon.dump
```

Phải chạy Alembic trước rồi mới chép dữ liệu. Chép cả bảng lẫn dữ liệu bằng một lệnh sẽ mất trigger `clear_moved_link` trên bảng `pois` (đã thử).

4. Kiểm tra: `docker compose exec -T db psql $env:NEON -c "SELECT (SELECT count(*) FROM pois), (SELECT count(*) FROM road_segments), (SELECT count(*) FROM area_stats)"` rồi chạy cùng câu lệnh với `-U vmm vmm` thay cho địa chỉ Neon. Hai kết quả phải bằng nhau.

## 2. Tệp dữ liệu trên Vercel Blob

Backend chỉ tải tệp khi có yêu cầu cần tới, nên lần mở đầu không phải chờ tất cả.

```powershell
docker compose exec backend python -m pipelines.publish_data --cong-khai
```

Lệnh tạo `data/deploy/<phiên bản>/`, khoảng 33 MB, không gửi gì ra ngoài. `--cong-khai` bỏ danh bạ công ty và các lớp giá thuê, giá bán (nguồn chỉ cho dùng nội bộ, phi thương mại hoặc chưa rõ quyền). Không có tham số này thì gói đủ như trên máy, khoảng 40 MB. Chủ repo tạo kho và đưa cho bạn `BLOB_STORE_ID`, `BLOB_READ_WRITE_TOKEN`. Cài [Vercel CLI](https://vercel.com/docs/cli) (`npm.cmd install -g vercel`) rồi tải lên. Ghi đúng phiên bản cần tải: trong `data/deploy` có thể còn gói khác chứa danh bạ.

```powershell
$env:BLOB_TOKEN = Read-Host "Dán BLOB_READ_WRITE_TOKEN"
$ban = "<phiên bản>"
$goc = (Resolve-Path "data/deploy/$ban").Path
Get-ChildItem $goc -Recurse -File | ForEach-Object {
  $ten = $ban + $_.FullName.Substring($goc.Length).Replace('\', '/')
  vercel.cmd blob put $_.FullName --access private --pathname $ten --force --rw-token $env:BLOB_TOKEN
}
```

Gửi lại cho chủ repo `DATA_STORE_URL`. Giá trị là `https://<mã kho>.private.blob.vercel-storage.com/<phiên bản>`; mã kho là phần đầu của địa chỉ kho, xem ở `BLOB_STORE_ID` hoặc đường dẫn mà lệnh tải lên in ra.

**Đổi dữ liệu về sau:** chạy lại lệnh tạo gói, tải thư mục phiên bản mới lên, đổi `DATA_STORE_URL`, triển khai lại. Bản cũ vẫn chạy với dữ liệu cũ nên quay lui được.

## 3. Hai dự án Vercel

Tạo hai dự án từ cùng repo; Root Directory lần lượt là `backend` và `frontend`. Vùng `sin1` đã khai trong `vercel.json`. Trong Environment Variables, tích "Enable access to System Environment Variables": mã dựa vào biến `VERCEL`.

Tạo khóa nội bộ, dùng chung cho hai dự án: `docker compose exec backend python -c "import secrets; print(secrets.token_urlsafe(32))"`

| Dự án | Biến | Giá trị |
| --- | --- | --- |
| Backend | `DATABASE_URL` | Địa chỉ Neon **có `-pooler`** |
| | `DB_POOL_MAX` | `2` |
| | `INTERNAL_API_KEY` | Khóa vừa tạo |
| | `DATA_STORE_URL` | Mục 2 |
| | `BLOB_READ_WRITE_TOKEN` | Tự có nếu tích "Add a read-write token env var to this connection" khi nối kho |
| | `PUBLIC_URL` | `https://vietmarketmap.vercel.app` |
| | `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET` | Khóa sandbox |
| Frontend | `BACKEND_URL` | Địa chỉ production của backend |
| | `INTERNAL_API_KEY` | Cùng khóa với backend |
| | `BACKEND_TIMEOUT` | `55` |
| | `WEMAP_ACCESS_TOKEN` | Token WeMap, giới hạn theo tên miền ở phía WeMap |
| | `CONTACT_EMAIL` | Email chung của nhóm |

Không cần đặt `DATA_DIR`, `COVERAGE_AUTO_SYNC`, `CLIENT_IP_HEADER`: trên Vercel mã tự chọn. Backend thiếu `INTERNAL_API_KEY` sẽ từ chối mọi yêu cầu.

Bản xem thử (Preview) nên dùng một nhánh Neon riêng, không ghi vào dữ liệu demo.

## 4. Sau khi triển khai

1. Mở thẳng địa chỉ backend `/health`: phải bị từ chối (403). `/docs` không mở được.
2. Mở trang bằng cửa sổ ẩn danh và điện thoại: bản đồ WeMap hiện đủ, không lỗi 401/403.
3. Thử đăng ký, vùng phục vụ, Studio, tải PDF và Excel.
4. VNPay: đăng ký IPN URL là `https://vietmarketmap.vercel.app/payment/ipn`, trả thử một đơn.
5. `/privacy` đã ghi Vercel và Neon, máy chủ ở Singapore, log giữ 1 giờ, lịch sử khôi phục 6 giờ (theo gói miễn phí). Đổi nhà cung cấp, vùng hoặc gói thì sửa lại và đổi `POLICY_VERSION`.
6. Xem log: không có lỗi 500, không lộ khóa.

## Giới hạn cần để ý

- **Vercel Blob miễn phí:** 1 GB lưu trữ, 10 GB truyền tải mỗi tháng. Vượt mức thì **bị khóa kho 30 ngày**. Một lần khởi động dùng hết mọi tính năng tải khoảng 40 MB, tức khoảng 250 lần khởi động như vậy mỗi tháng. Theo dõi trong tuần demo.
- **Phản hồi tối đa 4,5 MB:** lớn nhất đo được là 3,7 MB (`/roads` với 8.000 đường), `/regions` 3,1 MB.
- **Bộ nhớ đệm:** CDN giữ địa giới, điểm, đường, lớp thị trường và cà phê một ngày. Đổi dữ liệu trên Neon hoặc Blob thì Redeploy **dự án giao diện** `vietmarketmap` để có bản mới. Câu trả lời "chưa có dữ liệu" không bị giữ.
- **Neon ngủ sau 5 phút không dùng:** mở trang trước giờ demo 10 phút.
- **WeMap phía máy chủ** (`WEMAP_BACKEND_ENABLED`) để tắt: bộ đếm lượt gọi nằm trong bộ nhớ, mỗi máy chủ đếm riêng.

## Bỏ danh bạ công ty

Thêm vào lệnh `pg_dump`: `--exclude-table=companies --exclude-table=company_locations --exclude-table=location_reviews --exclude-table=address_candidates --exclude-table=company_map_evidence --exclude-table=company_map_extension --exclude-table=company_guides --exclude-table=company_references`, và tạo gói tệp bằng `--cong-khai`. Lớp danh bạ và lớp giá tự ẩn; lớp thị trường mở rộng và điểm gộp vẫn có, chỉ gồm điểm từ OpenStreetMap và Overture. Đã thử trên máy với mã `main` ngày 27/12/2026.

**Đưa danh bạ lên sau** (khi trưởng nhóm đồng ý): chép tám bảng trên bằng `pg_dump --data-only` với `-t` cho từng bảng, tạo gói không có `--cong-khai`, tải lên, đổi `DATA_STORE_URL` rồi triển khai lại. Gói đủ có cả lớp giá thuê, giá bán nên phải xem lại giấy phép trước.

**Nguồn:** [FastAPI trên Vercel](https://vercel.com/docs/frameworks/backend/fastapi), [Vercel Blob riêng tư](https://vercel.com/docs/vercel-blob/private-storage), [giá và hạn mức Blob](https://vercel.com/docs/vercel-blob/usage-and-pricing), [bộ nhớ đệm CDN](https://vercel.com/docs/caching/cdn-cache), [pooler của Neon](https://neon.com/docs/connect/connection-pooling), [phần mở rộng của Neon](https://neon.com/docs/extensions/pg-extensions). Đọc ngày 27/12/2026.
