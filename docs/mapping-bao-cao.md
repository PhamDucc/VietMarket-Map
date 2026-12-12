# Ánh xạ báo cáo - mã nguồn - bằng chứng

Cột "Bằng chứng" là ảnh chụp hoặc kết quả cần có sau khi chạy hệ thống trên máy của nhóm. Chỉ ghi vào báo cáo những gì có bằng chứng.

## Báo cáo tuần 1

| Nội dung báo cáo | Mã nguồn | Bằng chứng cần chụp |
|---|---|---|
| Bản đồ làm nền tảng, chọn địa bàn, quay lại cấp cao hơn (mục 2.1) | `web/src/MapView.tsx` | Ảnh toàn khu vực + ảnh sau khi click một phường (viền đậm) |
| Bật/tắt lớp, độ trong suốt, chú giải, đơn vị, nguồn (2.2) | `LeftPanel.tsx`, legend trong `App.tsx` | Ảnh bảng điều khiển trái + chú giải |
| Vẽ vùng khảo sát, đếm điểm bán và dân số (2.2) | `POST /regions/count`, `LeftPanel.tsx` | Ảnh vùng vẽ + kết quả đếm |
| Bản ghi chỉ tiêu: indicator_id, geo_code, period, unit, source_id, observation_status, quality_flag (3.1) | `db/init.sql` bảng `indicator_values` | Ảnh cấu trúc bảng (psql `\d indicator_values`) |
| Lớp hành chính, dân số, điểm bán và đối thủ (3.2) | `scripts/load_osm.py`, `load_population.py` | Số phường và số điểm nạp được (in ra khi chạy lệnh) |
| Hiện rõ "chưa có dữ liệu", "ước tính" ngay tại chỉ số (4.1) | `ProfileView`, `statusLabel` | Ảnh hồ sơ phường chưa có dân số |
| Tìm theo địa danh, có dấu tiếng Việt (4.2) | `GET /search` (unaccent) | Ảnh gõ "ha dong" ra "Hà Đông" |
| Điểm cơ hội, giải thích, đổi trọng số, độ tin cậy, "khảo sát tiếp" (4.3) | `api/app/scoring.py`, `RankView` | Ảnh tab Xếp hạng + ảnh mục "Vì sao?" + ảnh sau khi đổi trọng số |
| So sánh 2-5 phương án (4.3) | `RankView` (tick "so sánh") | Ảnh bảng so sánh |

Chưa có trong tuần 1-2: vùng 5-10-15 phút (cần WeRouting), tìm kiếm theo tiêu chí, bảng đối chiếu địa bàn cũ-mới.

## Báo cáo tuần 2

| Nội dung báo cáo | Mã nguồn | Bằng chứng cần chụp |
|---|---|---|
| Khởi tạo bản đồ WeMap (1.1) | `MapView.tsx` (`new wemapgl.Map({accessToken, container, ...})`) | Ảnh bản đồ chạy với token (che token) |
| Source + Layer, thêm sau `style.load` (1.2) | `MapView.tsx` hàm `ensure` | Ảnh các lớp ranh giới + điểm |
| Tương tác click/hover, flyTo (1.3) | `MapView.tsx` | Ảnh popup tên phường khi rê chuột |
| WeGeocoder, WeStyleSelector (1.3) | `MapView.tsx` (thêm trong try/catch) | Ảnh ô tìm địa chỉ + nút đổi style. Nếu plugin không hiện, ghi đúng thực tế |
| Thêm lại layer sau khi đổi style (1.5) | `style.load` gọi lại `ensure` | Đổi style rồi chụp lớp vẫn còn |
| Đánh giá nguồn dữ liệu (2.2) | `docs/data-sources.md`, bảng `sources` | Bảng đã điền số liệu thật |
| Tách trạng thái dữ liệu quan sát/ước tính/khảo sát (2.3) | cột `observation_status` | Ảnh hồ sơ có nhãn trạng thái |
| Công nghệ: React+TS, FastAPI, PostGIS, Redis, Docker Compose (3) | `docker-compose.yml`, `api/`, `web/` | Ảnh `docker compose ps` + `localhost:8000/docs` |

## Chỗ báo cáo cần sửa cho khớp với mã đã làm

1. **addInteraction (mục 1.3)**: mã dùng `map.on("click", "areas-fill", handler)` (API kiểu Mapbox, WeMap nêu là tương thích). Sửa câu trong báo cáo cho khớp.
2. **Đếm trong vùng khảo sát (mục 1.4)**: báo cáo ghi "Turf.js/PostGIS", mã làm bằng PostGIS. Bỏ Turf.js.
3. **WeRouting cho vùng 5-10-15 phút (mục 1.4)**: chưa làm. Ghi là "dự kiến tuần 3" hoặc bỏ khỏi bảng ánh xạ.
4. **Cache Redis**: hiện cache `/areas`, `/areas/{code}`, `/meta` (có dự phòng khi Redis lỗi). Ghi đúng phạm vi đó.
5. **Danh mục tài liệu tham khảo**: hai báo cáo trích dẫn [1] đến [11] nhưng chưa có danh mục. Bổ sung.
6. **Số liệu 34 tỉnh, 3.321 xã**: đối chiếu lại với nguồn chính thức trước khi giữ.
