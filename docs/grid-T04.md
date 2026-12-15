# T04 — lưới 250 m và WorldPop theo ô

Cập nhật 15/12/2026. Triển khai thuộc Tú; Ánh sở hữu API lưới và chấm điểm, Tùng sở hữu giao diện. Nội dung để Ánh cập nhật PLAN.md và mapping-bao-cao.md nằm trong phần bằng chứng dưới đây.

## Hợp đồng lưới

CLI `grid` mặc định phường 00166, phiên bản `cg250-v1`. Đọc hình học T03, chuyển thật sang EPSG:32648 bằng ST_Transform, dùng ST_SquareGrid(250, ...) với gốc cố định (0,0) trong CRS mét. Ô lưu là phần giao có diện tích dương với phường, chuyển về MultiPolygon EPSG:4326. Hàng là chỉ số theo trục northing, cột theo easting, không phải số thứ tự từ góc tây bắc.

ID: `GRID:{ward_code}:{grid_version}:{row_index}:{col_index}`. Điểm đại diện là tâm ô đầy đủ nếu nằm trong phần giao (bao gồm cạnh), nếu không dùng PointOnSurface của phần giao. Điểm này nằm trong hình ô và được lưu để Q/A/C dùng thống nhất; không tự tính lại tâm của GeoJSON trên frontend.

Thông số và SHA-256 hình phường lưu trong `sources.note`, source_id là `grid:{ward_code}:{grid_version}`. Cùng phiên bản phải có cùng metadata, hình, điểm đại diện và tập ô. Nếu khác, pipeline từ chối và rollback; tạo phiên bản mới, giữ nguyên phiên bản/chỉ tiêu/dự án cũ. Báo cáo phiên bản mới có `version_mapping` từ ô cũ sang ô mới với diện tích giao dương; đây chỉ là bảng đối chiếu hình học, chưa tự chuyển dự án hoặc chỉ tiêu.

Hàm `neighbors` đề xuất 8 ô chung cạnh/đỉnh cộng ô hiện tại bằng offset hàng/cột. Consumer cần lọc theo cùng phường/phiên bản và chỉ giữ ô thật tồn tại; chưa thống nhất dùng quy tắc này cho D với Ánh. Không có khảo sát địa phương, D vẫn NULL.

## Dân số và thiếu dữ liệu

WorldPop và tổng phường dùng chung hàm đọc window/mask tâm pixel. Mỗi tâm pixel thuộc phường được chuyển từ EPSG:4326 sang EPSG:32648 rồi gán bằng floor(northing/250), floor(easting/250). Điểm đúng cạnh thuộc ô phía bắc/đông. Không làm tròn tâm hoặc gán một pixel cho nhiều polygon bằng ST_Intersects. Nếu pixel được mask nhận nhưng không khớp ô có diện tích dương, pipeline từ chối, không bỏ ngầm.

`grid_metrics` lưu `population_cell`, `population_coverage`, kỳ năm nguồn, method_version `worldpop-center-utm48-v1`, source_id `worldpop`, metadata số tâm hợp lệ/tổng tâm, SHA-256 raster, nguồn cấu trúc lưới, modeled và lý do thiếu. Không tính Q/A/C/D trong T04. T07 cần đọc đúng bản ghi dân số theo phương pháp này, không ghép khác grid_version/kỳ; khi ghi method_version của Q/A/C cần chuyển các thành phần dân số có kiểm soát.

Population coverage là tỷ lệ **số tâm pixel có giá trị hợp lệ**, không phải tỷ lệ diện tích polygon hoặc độ tin cậy khảo sát. Ô có đủ tâm hợp lệ có tổng dân số giữ nguyên độ chính xác float, kể cả tổng bằng 0. Nếu có nodata thì population=NULL, reason=nodata; chỉ giữ tổng phần hợp lệ trong metadata chẩn đoán. Ô không nhận tâm pixel có population và coverage NULL, reason=no_pixel_centers; không suy dân số bằng 0 từ việc thiếu tâm. Tổng dân số toàn lưới để NULL nếu còn ô thiếu. `available_pixels_sum` chỉ để đối chiếu tổng trên các pixel có giá trị với chẩn đoán phường, không phải dân số đầy đủ của phường.

Chưa có phương pháp chia dân số một pixel theo diện tích giao polygon; đây là phương pháp gán theo tâm, có giới hạn rõ ở ô biên nhỏ hơn độ phân giải raster. Chỉ làm tròn lúc hiển thị, không làm tròn từng ô trước khi cộng. Các cột survey giữ sample_size=0 và survey_status=not_collected.

## Chạy lại và mẫu bàn giao

Trong backend, chọn DATABASE_URL của DB test đã nạp T03:

```powershell
# Xem trước, transaction rollback, vẫn xuất report/GeoJSON.
python -m pipelines.run grid
# Ghi dữ liệu đã kiểm tra vào DB đang chọn.
python -m pipelines.run grid --apply
# Chỉ cấu trúc lưới khi chưa có raster.
python -m pipelines.run grid --skip-population
```

Có `--ward-code`, `--grid-version`, `--period`, `--tif`, `--out` và `--geojson`. Mặc định raster ở data/raw/population. Máy Windows này cần PROJ_DATA trỏ `.venv/Lib/site-packages/rasterio/proj_data` như hướng dẫn T02; Docker không dùng đường dẫn Windows. Toàn bộ cấu trúc và dân số ghi trong một transaction; lỗi đọc raster hoặc đối soát phiên bản làm rollback cả lưới mới. Không đổi schema hay sửa migration cũ.

GeoJSON thật ở `data/processed/grid-cau-giay.geojson` có 82 ô cho Tùng thử; properties có cell_id, geo_code, grid_version, hàng/cột, diện tích mét vuông và representative_point GeoJSON. API lưới do Ánh phát triển riêng. Fixture nhỏ được commit ở `backend/tests/fixtures/test_grid_cells.geojson`: hai ô tổng hợp TEST-WARD, một ô đầy đủ và một ô biên, không phải ranh giới thật hoặc dữ liệu khảo sát. Fixture integration tự dựng hình mét tổng hợp để kiểm tra cấu trúc DB.

## Bằng chứng

Ruff/format/mypy qua; **68 test backend qua**, thêm 4 unit test và 3 integration test. Kiểm tra pixel đúng cạnh, số 0/nodata, raster nhỏ có tổng biết trước, ô trong cạnh 250 m trong sai số 0,01 m, hợp ô phủ ranh trong sai số diện tích 0,01 m², không chồng diện tích, điểm đại diện nằm trong hình, ID không đổi khi chạy lại và thay hình buộc tạo phiên bản mới nhưng giữ chỉ tiêu cũ. Upsert dân số không nhân bản, giữ NULL khi không có tâm.

Trên DB riêng `vmm_t03_test`, đã chạy xem trước, apply và apply lần hai: **82 ô, 82 bản ghi dân số**, gồm 70 ô đủ dữ liệu, 5 ô có nodata, 7 ô không nhận tâm pixel. Tổng 491 tâm, 476 hợp lệ; tổng phần hợp lệ khoảng 82.566,84469090961 người, khớp chẩn đoán phường của T02 trong sai số số học. Tổng dân số đầy đủ vẫn NULL. Đo phần chênh giữa union ô và hình phường sau chuyển về CRS mét khoảng 0,000002413 m²; sai số chồng diện tích khoảng 0,000000002 m². Không đánh đầy đủ dân số hoặc Q theo ô; hạn chế nguồn T02/T03 còn nguyên.

Report: `data/processed/grid-import-report.json`, `grid-rerun-report.json`; GeoJSON ở thư mục processed. DB dự án vmm giữ revision 0001, không thay đổi dữ liệu. Docker Desktop và dịch vụ db đã được khởi động để chạy test. Chưa tích hợp API lưới, frontend, hoặc chốt quy tắc ô kề với Ánh; không sửa các file thuộc hai thành viên còn lại.
