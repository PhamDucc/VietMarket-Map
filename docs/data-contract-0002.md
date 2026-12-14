# Hợp đồng dữ liệu migration 0002

Cập nhật 15/12/2026. Phần dữ liệu của Tú; Ánh nối migration 0003 bằng
`down_revision = "0002"`. Đây là hợp đồng schema, chưa phải bằng chứng đã nạp dữ liệu thật.

## Địa bàn và ô lưới

- `geo_entities(geo_code, entity_type)` đăng ký mã duy nhất cho `admin` hoặc `grid`.
  FK ghép và CHECK của bảng con ngăn dùng mã ô như mã hành chính hoặc ngược lại.
- `admin_units` giữ cấu trúc cũ, thêm `entity_type='admin'`. Trigger đăng ký mã trước
  INSERT/UPDATE để loader hiện tại và fixture SQL cũ vẫn chạy được. Mã đã ghi không được đổi
  tại chỗ; chuyển mã bằng cách tạo địa bàn mới và di chuyển tham chiếu trong transaction.
- `grid_cell.cell_id` có tiền tố `GRID:`, ví dụ `GRID:00166:v1:0:0`; ID thực tế do T04 tạo
  từ phường, phiên bản, hàng/cột. `geo_code` là phường cha có `level='xa_phuong'`.
- Lưới có CRS dựng 32648, kích thước 250 m; `geom` lưu MultiPolygon 4326 đã cắt theo phường.
  `representative_point` phải được geometry bao phủ. Bản ghi unique theo phường/phiên bản/hàng/cột.
- Trigger AFTER DELETE xóa mã registry và cascade chỉ tiêu tương ứng. Xóa phường cũng xóa ô con;
  kiểm kê dự án/dữ liệu phụ thuộc trước khi xóa thật. Không xóa trực tiếp registry khi bảng con còn tồn tại.

## Chỉ số và độ phủ

- `indicator_values` giữ các cột và PK của 0001. FK `geo_code` chuyển sang registry;
  chỉ tiêu ô ghi `geo_code=cell_id`. `quality_flag`, `geography_version` đã có, không thêm trùng.
- Consumer chọn đúng `cell_id`, kỳ, nguồn và `geography_version=grid_version`.
  Không trộn phiên bản lưới hoặc phương pháp khi tính điểm.
- Bốn ID là `q_raw`, `a_raw`, `c_raw`, `d_raw`; Tú ghi, Ánh đọc. Q/A/C do T07 tính;
  công thức hệ số trong PLAN-TU còn là đề xuất cần chốt trước tích hợp.
- Trong phạm vi không khảo sát, D thiếu dữ liệu (null hoặc bản ghi chưa có), không phải 0.
  `grid_metrics.sample_size=0`, `survey_status='not_collected'` được DB ràng buộc.
  Ánh chốt chính sách tính S khi thiếu D; trước đó không công bố điểm cần D như điểm đầy đủ.
- `grid_metrics` khóa theo ô/phiên bản/kỳ/phương pháp; FK ghép ngăn dùng sai grid_version.
  Lưu dân số, tỷ lệ phủ raster, số trường/văn phòng/giao thông/quán trong 400 m,
  khoảng cách đường/trạm, số quán xác minh, ngày nguồn và metadata nguồn/cảnh báo.
- `roads`: osm_id, highway, name, geometry MultiLineString 4326, nguồn/ngày quan sát.
- `data_coverage`: nguồn, lớp, kỳ, batch, complete/partial/failed, MultiPolygon 4326,
  accessed_at và metadata. Tệp tải thành công chưa tự chứng minh phủ đầy đủ vùng đệm.
- Các geometry chính và biểu thức geography phục vụ đo mét có GIST; điểm đại diện có
  chỉ mục geography. Tối ưu truy vấn bằng EXPLAIN thực hiện khi có truy vấn và dữ liệu T07.

## Khách hàng từ báo cáo công khai

- `market_insights` lưu riêng số liệu thứ cấp: nguồn/phiên bản, chỉ tiêu/phân nhóm, kỳ,
  phạm vi địa lý, đối tượng, `study_sample_size`, mẫu số, giá trị/đơn vị, phương pháp,
  trang, URL và giới hạn. Không có FK gán dữ liệu này cho ô Cầu Giấy.
- Không tạo `survey_response`; không biến 200 người nghiên cứu Q&Me thành 200 phiếu của nhóm.
  Endpoint tương lai `/survey/summary` giữ sample_size địa phương bằng 0 và trả reference_insights riêng.

## POI và tương thích

- Thêm brand, brand_source, price_range, open_hours, verify_status, verified_at,
  verification_source. Các giá trị không biết để null; trạng thái mặc định unverified.
- confirmed_open/closed/invalid cần ngày và nguồn bằng chứng; có trên OSM không đủ để tự xác minh.
  Trigger đồng bộ boolean verified: chỉ confirmed_open là true.
- Cờ verified cũ được lưu trong legacy_verified. Upgrade chuyển các quán cũ sang unverified
  vì boolean không có bằng chứng nguồn/ngày; downgrade phục hồi cờ cũ của những bản ghi đó.
  Vì vậy n_verified có thể giảm sau upgrade, đây là thay đổi có chủ đích.
- area_stats giữ tên/cột cũ, loại closed/invalid khỏi tập đếm; area_overview giữ chữ ký API.
  Fixture test mới khai bằng chứng tổng hợp rõ ràng, không dùng làm bằng chứng xác minh thật.

## Kiểm thử và vận hành

- `backend/tests/integration/test_migrations.py` có dữ liệu tổng hợp trong schema transaction
  riêng: kiểm tra nâng/hạ/nâng lại, bảo toàn chỉ tiêu hành chính, FK, cleanup, trạng thái
  POI, dữ liệu thứ cấp và chỉ mục. Rollback schema test sau mỗi ca.
- Chạy test chỉ với database test riêng. tests.seed xóa schema qua downgrade base,
  không trỏ TEST_DATABASE_URL tới database phát triển hoặc production.
- Downgrade 0002 xóa dữ liệu lưới/báo cáo/đường/độ phủ và chỉ tiêu ô; chỉ dùng cho kiểm thử.
  Backup trước nâng cấp thật; chưa áp migration này lên DB dữ liệu hiện có trong tác vụ T01.

## Bằng chứng bàn giao T01 ngày 15/12/2026

- Database riêng `vmm_t01_test`: Alembic revision 0002; repository hiện có một head 0002.
- Toàn bộ backend: 39 test qua, gồm 4 ca migration và 16 ca API; ruff lint,
  format check và mypy qua. Test dùng dữ liệu tổng hợp, không tải nguồn ngoài.
- Có cảnh báo thư viện Starlette/httpx đã cài; không có test thất bại.
- DB dữ liệu dự án chưa được nâng cấp, chưa có review/merge hoặc migration 0003.
- Ánh phụ trách cập nhật PLAN.md và mapping-bao-cao.md theo vùng file trong worklog:
  có thể ghi phần schema bổ sung đã triển khai/test, nhưng không đánh hoàn thành
  tạo lưới thực, tính chỉ số, nạp báo cáo, khảo sát hoặc triển khai demo.
