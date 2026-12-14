# T02 — phạm vi phường và nạp có kiểm soát

Cập nhật 15/12/2026. File thuộc Tú; thay đổi PLAN.md và mapping-bao-cao.md bàn giao Ánh theo worklog. Không sửa frontend/scoring của thành viên khác.

## Cách nạp mới

`osm` và `worldpop` nhận `--ward-code`, mặc định `WARD_CODE=00166`. Bắt buộc có phường cấp `xa_phuong`, không dùng tỉnh/VN/demo thay cho phường. Hình phân tích lấy từ catalog T03 đã nạp. CLI OSM không còn quyết định danh sách phường qua BBOX; tham số `--skip-boundaries` cũ được giữ để tương thích, ranh giới không bị tải lại dù có hay không cờ này.

Vùng tải là `ST_Buffer(geom::geography,800)::geometry`. Khung tải mặc định lấy envelope của vùng đệm; thứ tự CLI `south,west,north,east`. API bbox vẫn dùng `west,south,east,north`, không dùng chuỗi CLI trực tiếp cho API. Phường thực cho khung khoảng `21.010457,105.770953,21.049066,105.809031`; các số này là kết quả kiểm tra, không hardcode vào cấu hình. Compose/CLI cùng mặc định mã 00166, BBOX trống và OSM admin_level=6. `.env` cũ có BBOX sẽ tiếp tục ghi đè và được log.

POI ở góc BBOX nhưng ngoài vùng đệm được bỏ qua. Đường cần có phần giao dài dương với vùng đệm; lưu hình toàn tuyến OSM để lần nạp vùng khác không làm mất phần tuyến cũ. Không gán độ phủ cho phần ngoài vùng tải. BBOX hẹp hơn buffer ghi partial. Các bản raw cũ không có query/bbox truy nguyên chỉ nạp partial; không suy khung tải từ điểm cực trị của các POI.

Loader POI upsert theo osm_id; giữ id/brand/price_range/open_hours và bằng chứng. Bản ghi nguồn khác hoặc trạng thái đã xác minh được giữ nguyên kể cả tên/tọa độ khi nguồn OSM thay đổi; cần đối soát riêng. Điểm không xuất hiện trong lần tải không bị xóa hay tự đánh đóng. `observed_at` chỉ lấy ngày timestamp sửa đối tượng OSM khi có, không coi là ngày xác minh cửa hàng và không lấy ngày chạy ETL thay thế. Raw cũ thiếu timestamp thì giữ NULL hoặc giá trị đã có.

WorldPop chỉ upsert một phường và kỳ được chọn, gắn geography_version và modeled; không xóa dân số nguồn khác, kỳ khác, tỉnh/VN hoặc phường ngoài phạm vi. Nodata và pixel ngoài raster không được thay thành dân số 0; pixel 0 hợp lệ vẫn được chấp nhận. Nếu thiếu ô, indicator của đúng mã/kỳ được ghi NULL với lý do và coverage=partial. Theo [tài liệu WorldPop](https://api.worldpop.org/v3/documentation), nodata khác giá trị 0 có nghĩa không có người; vì vậy chưa tự phân bổ phần thiếu.

## Transaction, nguồn và lưu vết

POI, đường, nguồn, coverage và refresh thống kê nằm trong một transaction của CLI. Lỗi lớp đường sau khi đã ghi POI làm rollback cả POI. Raw của lần thử có thể đã lưu nhưng không đồng nghĩa đã nạp DB. Không chạy hai lần nhập OSM đồng thời; khóa advisory bảo vệ transaction. Nạp WorldPop cũng trong một transaction và khóa đọc hình phường khi tính. Metadata nguồn cập nhật accessed_at; không viết ngày ETL vào updated_at như ngày nguồn.

Mỗi đợt lưu raw JSON, SHA-256, bbox, analysis_geom, fetch_geom, coverage_geom, mã/phiên bản phường, số chèn/cập nhật/giữ/bỏ ngoài vùng, thời điểm snapshot OSM và query/endpoint nếu tải trực tiếp. Coverage complete chỉ nghĩa truy vấn lớp OSM thành công trên phạm vi đã ghi, không chứng minh kiểm kê hết cơ sở thực tế. Overpass có remark hoặc thiếu elements không được nạp. Endpoint dự phòng đổi từ địa chỉ Kumi cũ sang Private.coffee theo [danh sách máy chủ OSM](https://wiki.openstreetmap.org/wiki/Overpass_API); hỗ trợ GET khi POST gặp lỗi.

## Kiểm kê và backup DB dự án

Trước T02, DB `vmm` ở revision 0001 có 12 vùng cấp demo, 628 POI, 12 chỉ tiêu và một nguồn demo; không có mã OSM cũ để chuyển. Inventory tại `data/processed/backups/vmm-before-T02-inventory.json`. Dump đầy đủ ở `vmm-before-T02.dump`; dữ liệu đã phục hồi thử vào DB riêng `vmm_t02_restore_check`, số bản ghi các bảng khớp inventory.

Máy cục bộ có client PostgreSQL 18 còn server PostgreSQL 16. Phục hồi trực tiếp bằng pg_restore 18 báo server không hỗ trợ `transaction_timeout`. Đã xuất SQL từ dump, bỏ riêng dòng SET đó trong bản SQL phục hồi, rồi psql với ON_ERROR_STOP=1 vào DB kiểm tra. File dump gốc không sửa. Nên dùng client 16 cùng server khi vận hành. Các file backup/raw/log đều nằm trong data bị Git bỏ qua.

Pipeline không tự xóa demo hoặc dữ liệu ngoài phạm vi. Cần luôn xem `has_demo` và lọc cấp/mã khi đọc; không dùng các điểm demo làm đầu vào tính Q/A/C. Việc hiển thị toàn bộ vùng mặc định và consumer chấm điểm thuộc Ánh/Tùng cần tích hợp theo phạm vi đã bàn giao.

## Lệnh

Tại `backend/`, đặt DATABASE_URL của DB muốn nạp, đã nâng lên 0002 và có catalog T03:

```powershell
python -m pipelines.run osm --scope-only
python -m pipelines.run osm --probe
python -m pipelines.run osm --ward-code 00166
python -m pipelines.run worldpop --ward-code 00166 --period 2025

# Khi chỉ dùng raw hiện có: coverage luôn partial.
python -m pipelines.run osm --input ../data/raw/osm/poi_cau_giay.json --roads-input ../data/raw/osm/roads_cau_giay.json
```

Windows đang có PROJ của PostgreSQL xung đột với rasterio; trước lệnh WorldPop cục bộ đặt biến chỉ trong phiên shell:

```powershell
$env:PROJ_DATA=(Resolve-Path .venv/Lib/site-packages/rasterio/proj_data).Path
```

Trong Docker dùng `docker compose exec backend python ...`; không cần đường dẫn PROJ trên máy Windows. Không chép giá trị token vào lệnh/log.

## Kết quả kiểm tra

Ruff/format/mypy qua; 61 test backend qua. Test mới kiểm tra buffer mét, bỏ góc BBOX, giữ ID/brand/xác minh/điểm vắng, không xóa đơn vị khác, chỉ cập nhật đúng mã/kỳ dân số, giữ NULL khi thiếu, độ phủ raw partial và rollback nhiều lớp. Raster tổng hợp có ca 0 hợp lệ và nodata.

Trên DB riêng `vmm_t03_test`, raw cũ có 596 POI nằm trong vùng đệm, bỏ 5.650 điểm ngoài vùng; 981 đường giao vùng tải, chưa chứng minh raw phủ đủ 800 m. Raster thật có 476/491 ô hợp lệ, 15 ô thiếu; chỉ tiêu dân số phường để NULL. Tổng trên ô có giá trị khoảng 82.566,845 người nằm riêng trong log chẩn đoán, không được dùng làm dân số đầy đủ. Dữ liệu thiếu này còn ảnh hưởng T04/T07; chưa đủ để nghiệm thu Q theo ô toàn vùng.

Probe trực tiếp thành công: khung có ranh giới cấp 6 và tổ dân phố cấp 9; raw phường xác nhận relation 19335053 cấp 6. Hai lần thử tải POI/đường đầy đủ không thành công: máy chủ chính trả 502, endpoint dự phòng không trả JSON hợp lệ, kể cả sau khi bổ sung GET. Transaction không nạp phần dở dang. Chưa chứng minh được độ phủ 800 m của nguồn hiện có; T02 còn mở ở nghiệm thu dữ liệu. DB dự án vmm chưa nâng migration hoặc thay đổi dữ liệu; các lần nạp thật chỉ trên DB riêng. Backup/inventory, báo cáo offline và WorldPop trong data/processed/ là bằng chứng chạy, không commit lên Git.
