# Bàn giao T03 — danh mục mã và ranh giới

Cập nhật 15/12/2026. T03 được thực hiện trước T02 vì T02 cần mã và hình học phường đã đối chiếu. Chỉ thay các phần thuộc Tú. Việc cập nhật PLAN.md và mapping-bao-cao.md bàn giao cho Ánh theo phân vùng worklog.

## Nguồn và kết quả

Hai XLS trong `data/raw/admin/` là bản xuất danh mục hành chính tại mốc **01/07/2025**, do người dùng tải từ https://danhmuchanhchinh.nso.gov.vn/. Đã đọc các bản ghi LABEL trong workbook BIFF, lấy đủ 34 tỉnh và phường Cầu Giấy **00166**, cha **01**. CSV nhỏ trong `backend/pipelines/catalogs/` lưu mã dạng chuỗi, tên, cấp, cha, ngày tra danh mục và relation OSM. `admin_provenance.json` lưu checksum hai XLS; CLI từ chối nếu XLS đổi mà chưa đối soát catalog. Đây là catalog cố định cho đợt dữ liệu này; không phải bộ đọc XLS đa dụng hoặc bảng chuyển đổi mọi đơn vị cũ–mới.

Hai GeoJSON OSM tải ngày 15/12/2026 có đủ 35 ranh giới tương ứng. Các điểm nhãn không phải đơn vị hành chính được bỏ qua. Cả 35 hình đều hợp lệ, không cần sửa. Tên OSM của Bắc Ninh, Quảng Ninh và Đồng Nai có tiền tố “Thành phố” khác danh mục năm 2025; tên lưu lấy theo danh mục, chênh lệch giữ trong log. Không suy mã từ ISO 3166-2. Metadata nguồn raw trước đây gắn nhầm tên XLS với OSM; phải phân biệt nguồn mã và nguồn hình học.

Phiên bản kết hợp: `catalog-2025-07-01_osm-2026-12-15`. Đây **không phải** xác nhận hình OSM đúng với địa giới lịch sử 01/07/2025. `valid_from` của dòng mới để NULL vì ngày tra danh mục/ngày ban hành văn bản chưa chứng minh ngày hiệu lực của hình. Không ghi ngày tải vào ngày hiệu lực. Còn cần đối soát mốc hiệu lực và sự tương thích hai thời điểm trước khi nghiệm thu đầy đủ.

Hình học theo ODbL 1.0, ghi nguồn © OpenStreetMap contributors. Điều khoản tái sử dụng danh mục chính thức chưa xác định trong bản xuất; manifest ghi rõ điều này, không gán ODbL cho XLS. Manifest lưu URL, ngày lấy theo ghi chép người tải, phiên bản, CRS và SHA-256. Ngày lấy không được kiểm chứng độc lập bằng máy chủ.

## Kiểm tra hình học và cây

Kết quả gồm **36 đơn vị**: `VN` → 34 đơn vị `tinh`; `01` → duy nhất phường thí điểm `00166` cấp `xa_phuong`. `VN` cấp `quoc_gia`, hình là union toàn bộ tỉnh, không bỏ phần rời bằng cách chọn polygon lớn nhất. Nguồn Khánh Hòa có 8 phần, Hải Phòng 2 phần; hợp toàn quốc còn 9 phần. Đây là bảo toàn các phần có trong nguồn, chưa phải kiểm chứng đầy đủ mọi đảo.

PostGIS đo hình phường khoảng **3,934 km²**, nằm trong hình Hà Nội theo kiểm tra tỷ lệ giao. Hình union toàn quốc khoảng **517.686,813 km²**. Con số này là diện tích hình OSM, **không phải diện tích đất liền chính thức**; chưa tách biển/mặt nước, chưa kiểm chứng chênh lệch với số diện tích công bố. Không dùng để khẳng định diện tích hành chính thống kê hoặc suy mật độ theo diện tích đất liền. T06 cần giữ riêng diện tích công bố và diện tích hình học.

Transform từ chối mã/relation trùng, thiếu đơn vị, sai tên/cấp, CRS không hỗ trợ, tọa độ ngoài phạm vi hợp lý, hình rỗng hoặc sai loại. Hình không hợp lệ chỉ sửa khi có `--repair-invalid`, ghi vào audit; từ chối nếu sửa không tạo polygon hợp lệ. Loader kiểm tra diện tích theo ngưỡng phát hiện lỗi đơn vị, không coi ngưỡng này là chứng nhận diện tích đúng.

## Chạy lại

Trong `backend/`, dùng DATABASE_URL của DB đã nâng lên 0002. Các lệnh sau dùng dữ liệu raw của người dùng, không gọi mạng:

```powershell
# Mặc định là xem trước: thực thi toàn bộ kiểm tra trong transaction rồi rollback.
python -m pipelines.run admin --out ../data/processed/admin-dry-run.json

# Sau khi kiểm tra log, ghi vào DB đang chọn.
python -m pipelines.run admin --apply
```

Trong Docker, thay `python` bằng `docker compose exec backend python`; đường dẫn mặc định lấy từ DATA_DIR=/data. Không chạy lại vào DB dự án trước khi T02 kiểm kê và tạo snapshot. Không commit raw hoặc báo cáo xử lý lớn. Các hash, mapping và kiểm tra nằm trong log tại `data/processed/`.

Loader dùng transaction, khóa đồng thời, upsert, refresh materialized view trong cùng transaction. Không xóa đơn vị ngoài danh sách. Với mã OSM cũ được mapping, chỉ chuyển chỉ tiêu nếu không trùng khóa và hình cũ bằng hình mới; giữ metadata kỳ/nguồn/phiên bản chỉ tiêu. Xung đột, địa bàn con hoặc tham chiếu ngoài chỉ tiêu (kể cả FK cascade) làm rollback toàn bộ. Không đổi hình khác phiên bản của mã đã tồn tại; cần đối soát riêng. Không tự chuyển ô lưới/dự án sang mã mới.

## API và bàn giao consumer

`GET /api/v1/regions?level=tinh&parent=VN` trả 34 tỉnh. `?level=xa_phuong&parent=01` trả phường thí điểm. Frontend cần gửi `level` để tránh tô chồng tỉnh, phường và cả nước; Tùng cập nhật phần của mình.

GeoJSON properties và profile bổ sung `poi_coverage_status`: `complete`, `partial`, `unknown`. `complete` đòi một bản ghi `data_coverage` lớp `pois` trạng thái complete bao trọn hình địa bàn; giao một phần là partial; không có bằng chứng là unknown. Trạng thái này mô tả bằng chứng của đợt đã ghi, chưa khẳng định dữ liệu còn mới. T02 phải ghi phạm vi/kỳ/đợt tải thật; hiện các điểm cũ không đủ metadata nên unknown.

Các `n_*` giữ kiểu integer để tương thích consumer, nghĩa là **số bản ghi đã nạp**, không phải tổng số cơ sở thực tế. Khi không có điểm và chưa phủ đủ nguồn, density là null; profile luôn ghi chú khi độ phủ chưa đầy đủ. Tùng cần hiển thị “chưa có dữ liệu” theo status thay vì đọc 0 là địa bàn không có quán; Ánh cần kiểm tra consumer chấm điểm không suy độ tin cậy từ số 0. Chưa sửa frontend hoặc scoring thuộc hai thành viên đó.

Thống kê dân số đa giác chỉ cộng `xa_phuong`, tránh cộng lại dân số tỉnh và VN. Chưa có phường phủ vùng vẽ thì không lấy dân số tỉnh để giả lập dân số chi tiết; kết quả thiếu vẫn theo hợp đồng API hiện có.

## Bằng chứng và phần còn mở

Ruff, format và mypy backend qua. **52 test backend qua**, gồm 8 unit test mới cho catalog/hình học và 5 lượt integration test mới cho rollback, remap, FK cascade tới cả admin_units/geo_entities, cây API, coverage và cộng dân số một cấp. Fixture hình học tổng hợp, không cần raw để chạy CI.

Dữ liệu thật được chạy xem trước rồi nạp và chạy lại trên DB riêng `vmm_t03_test`, revision 0002; báo cáo nằm ở `data/processed/admin-dry-run.json`, `admin-import-report.json`, `admin-rerun-report.json`. DB dự án `vmm` chưa bị thay đổi. Chưa nghiệm thu hiệu lực lịch sử, diện tích đất liền, tính đầy đủ đảo hoặc hiển thị frontend. Bước tiếp theo là T02: snapshot/kiểm kê DB dự án, nạp hành chính có kiểm soát, khóa phạm vi phường và đệm tải 800 m rồi sửa loader OSM/WorldPop.
