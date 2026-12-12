# VietMarket Map

Đồ án nhóm 4 môn Thương mại điện tử: hệ thống tìm hiểu thị trường và nhu cầu khách hàng Việt Nam trên bản đồ số.
Phạm vi tuần 1-2: bản đồ xã/phường + lớp điểm bán + hồ sơ khu vực + tìm kiếm + vẽ vùng khảo sát + xếp hạng thử nghiệm.

Stack: WeMap GL JS · React + TypeScript (Vite) · FastAPI · PostgreSQL/PostGIS · Redis · Docker Compose.

## Chạy lần đầu (làm đúng thứ tự)

**Bước 1. Cài công cụ** (chỉ làm một lần): Docker Desktop, Git. Mở Docker Desktop và đợi nó báo "running".

**Bước 2. Mở terminal trong thư mục dự án.**
Windows: mở thư mục `vietmarket-map` trong File Explorer, bấm vào thanh địa chỉ, gõ `cmd`, Enter.
Mac/Linux: mở Terminal rồi `cd` vào thư mục này.

**Bước 3. Tạo file cấu hình và dán token WeMap.**
- Windows: `copy .env.example .env`  |  Mac/Linux: `cp .env.example .env`
- Lấy WeMap Access Token theo hướng dẫn tại https://docs.wemap.asia/vi/web-sdk (mục Điều kiện tiên quyết).
- Mở file `.env` bằng Notepad, dán token sau dấu `=` của dòng `WEMAP_ACCESS_TOKEN=` (không dấu nháy, không khoảng trắng).
- Nếu WeMap cho giới hạn tên miền, thêm `localhost` vào danh sách được phép.

**Bước 4. Khởi động.**
```
docker compose up -d --build
```
Lần đầu mất vài phút. Kiểm tra bằng `docker compose ps` (db, redis, api, web đều "running").
- Giao diện: http://localhost:5173
- Tài liệu API (Swagger): http://localhost:8000/docs

**Bước 5. Nạp dữ liệu thật từ OpenStreetMap.** Chạy lần lượt:
```
docker compose exec api python -m scripts.load_osm --probe
docker compose exec api python -m scripts.load_osm
```
- Lệnh `--probe` liệt kê các cấp hành chính có trong khung bản đồ. Nếu cấp có tên xã/phường không phải 8, sửa `ADMIN_LEVEL` trong `.env`, chạy `docker compose up -d` lại, hoặc thêm `--admin-level N` vào lệnh thứ hai.
- Đổi khu vực nạp bằng `BBOX=south,west,north,east` trong `.env`. Mặc định phủ Cầu Giấy, Thanh Xuân, Nam Từ Liêm, Hà Đông.
- Nếu Overpass quá tải hoặc báo lỗi, chờ vài phút chạy lại, hoặc thu nhỏ BBOX.
- Chỉ để thử giao diện khi chưa nạp được: `docker compose exec api python -m scripts.seed_demo`. Dữ liệu này là số ngẫu nhiên, giao diện sẽ hiện banner đỏ. Không chụp ảnh nộp báo cáo khi còn banner này.

Tải lại trang http://localhost:5173 để thấy bản đồ.

**Bước 6. Nạp dân số.**

*6a. Dân số ước tính cấp phường từ WorldPop (nên làm ngay, phủ đủ mọi phường).* Tải file GeoTIFF (~72 MB) vào thư mục `data/raw/` (thư mục này đã có trong `.gitignore`):
https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/VNM/v1/100m/constrained/vnm_pop_2025_CN_100m_R2025A_v1.tif
rồi chạy:
```
docker compose up -d --build api
docker compose exec api python -m scripts.load_worldpop
```
Số này được gắn nhãn **"Ước tính"** trên giao diện. Nó sát số công bố ở phần lớn các phường, nhưng có thể thấp hơn nhiều ở khu đông đúc như phố cổ (xem `docs/data-sources.md`).

*6b. Dân số công bố (nếu có nguồn thật). Số này được ưu tiên hơn WorldPop.*
```
docker compose exec api python -m scripts.export_population_template
```
Mở `data/population_template.csv` bằng Excel, điền cột `population`, `period` (năm) và `source_note` (ghi rõ nguồn) cho phường nào bạn có số liệu công bố. Không đoán số. Phường để trống sẽ hiện "chưa có dữ liệu". Lưu file (CSV UTF-8) rồi chạy:
```
docker compose exec api python -m scripts.load_population
```

**Bước 7. Chụp bằng chứng cho báo cáo** (danh sách trong `docs/mapping-bao-cao.md`) và điền bảng nguồn dữ liệu trong `docs/data-sources.md`.

## Đưa lên GitHub

1. Vào https://github.com/new, đặt tên `vietmarket-map`, chọn Private hoặc Public, **không** tick "Add a README", bấm Create repository.
2. Trong terminal ở thư mục dự án:
```
git init
git add .
git commit -m "Tuan 1-2: ban do WeMap, API FastAPI, PostGIS, nap du lieu OSM"
git branch -M main
git remote add origin https://github.com/<ten-ban>/vietmarket-map.git
git push -u origin main
```
3. Trước khi push, chạy `git status` và chắc chắn **không thấy file `.env`** (đã có trong `.gitignore`). Nếu lỡ đẩy token lên GitHub, thu hồi token đó và tạo token mới.
4. Cả nhóm cùng làm: mỗi người `git clone` về, tạo nhánh riêng (`git checkout -b ten-ban/ten-viec`), commit đều, mở Pull Request. Lịch sử commit cũng là bằng chứng tiến độ.

## Cấu trúc

```
docker-compose.yml     db (PostGIS), redis, api, web
db/init.sql            schema: sources, admin_units, pois, indicator_values, view tổng hợp
api/app/               FastAPI: main.py (endpoint), scoring.py (điểm cơ hội), cache.py, db.py
api/scripts/           load_osm, seed_demo, export_population_template, load_population
web/src/               React + TS: MapView (WeMap), LeftPanel, RightPanel, App
data/                  file CSV nhập tay (population_template.csv)
docs/                  ánh xạ báo cáo - mã nguồn, bảng nguồn dữ liệu
```

## API chính

| Endpoint | Việc |
|---|---|
| `GET /areas` | GeoJSON ranh giới + chỉ số để tô màu |
| `GET /areas/{geo_code}` | Hồ sơ khu vực, ghi chú thiếu dữ liệu, nguồn |
| `GET /pois?bbox=w,s,e,n&category=cafe,transit` | Điểm bán, trường, văn phòng, giao thông |
| `GET /search?q=` | Tìm phường, không phân biệt dấu |
| `POST /regions/count` | Đếm điểm và dân số ước tính trong vùng vẽ tay |
| `POST /rank` | Điểm cơ hội thử nghiệm theo trọng số, kèm giải thích và độ tin cậy |

## Xử lý sự cố

- **Bản đồ trắng, báo 401**: token thiếu hoặc sai. Sửa `.env`, rồi `docker compose up -d --force-recreate web`.
- **"Không kết nối được API"**: chạy `docker compose logs api`. Thường do db chưa sẵn sàng, đợi 20 giây.
- **Đổi schema trong `db/init.sql`**: `docker compose down -v` (xóa dữ liệu) rồi `up` lại và nạp lại.
- **Cổng 5432/8000/5173 bị chiếm**: đổi cổng bên trái dấu `:` trong `docker-compose.yml`.
- **Chưa nạp dân số**: bình thường. Điểm xếp hạng sẽ thiếu thành phần quy mô và độ tin cậy giảm tương ứng.

## Chưa làm (tuần 3 trở đi)

Vùng phục vụ 5-10-15 phút (WeRouting), khảo sát nhu cầu khách hàng, đối chiếu mã hành chính cũ-mới, và các chức năng thương mại điện tử (tài khoản, gói trả phí, thanh toán sandbox, xuất báo cáo).

## Ghi nguồn

Ranh giới và điểm quan tâm lấy từ OpenStreetMap, © OpenStreetMap contributors, giấy phép ODbL. Công thức điểm cơ hội là thiết kế thử nghiệm, chưa được xác thực.
