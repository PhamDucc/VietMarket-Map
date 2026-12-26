# Đối chiếu doanh nghiệp Hà Nội và rà soát hai đề bài

Kết quả trên dữ liệu nội bộ ngày 26/12/2026. Phạm vi gồm 34 tỉnh, thành ở cấp tổng quan và Hà Nội ở cấp chi tiết. Tình huống ra quyết định hiện tập trung vào đồ uống mang đi.

## Kết quả có thể trình bày

| Chỉ tiêu | Ban đầu | Khi bật lớp kết hợp |
|---|---:|---:|
| Hồ sơ hợp lệ trong danh bạ | 19.468 | 19.468 |
| Có mốc hiển thị | 8.081 | 8.331 |
| Tỷ lệ theo hồ sơ | 41,51% | 42,79% |
| Cặp tọa độ khác nhau khi lấy một mốc mỗi hồ sơ | 3.912 | 4.137 |
| Hồ sơ đã duyệt | 51 | 51 |
| Chưa có mốc | 11.387 | 11.137 |

250 đề xuất tại 229 cặp tọa độ ở 46 xã/phường tạo thêm 225 cặp tọa độ so với bản một mốc mỗi hồ sơ. 241 đề xuất khớp địa chỉ, 2 có thêm tín hiệu thương hiệu, 4 dùng mốc tòa nhà và 3 dùng mốc ngõ ngắn. Chưa có trường hợp nội suy hoặc địa chỉ dạng gạch chéo nào vượt qua toàn bộ điều kiện cho hồ sơ mới. Có 180 đề xuất thay mốc cũ để kiểm tra riêng. Không thay đổi PostGIS, nhãn xác minh, thứ hạng, mô hình nhu cầu hoặc báo cáo cũ.

Danh bạ ban đầu có 19.470 dòng. Hai bản ghi bị che vì trùng mã đăng ký và địa chỉ với hồ sơ duyệt. Trong số 8.081 hồ sơ hiển thị sẵn, 3.340 có điểm thuộc nhóm địa chỉ với nhiều mức tin cậy, 1.584 có chỉ dẫn và 3.157 có mốc tham khảo. Con số 4.214 vị trí trong báo cáo cũ tính cả nhiều chỉ dẫn trên một hồ sơ. Không so trực tiếp với bảng trên.

Trong 266 hồ sơ thử ban đầu, 176 còn đạt yêu cầu, 88 có các điểm cùng địa chỉ mâu thuẫn và 2 có mâu thuẫn với mốc tòa nhà. Quy trình mới tìm thêm 74 hồ sơ khác. Tổng cuối là 250. Các nơi tăng nhiều nhất gồm Yên Hòa và Thanh Xuân, mỗi phường 17 hồ sơ. Đống Đa và Từ Liêm mỗi phường thêm 15.

## Cách tạo và kiểm tra

Máy chạy ứng dụng chỉ cần hai tệp cơ sở dữ liệu trong `data/processed/`. Để dựng lại từ nguồn, chuẩn bị [hai đợt mở rộng](market-expansion.md), `data/exports/hanoi/danh_ba_tong_hop.csv`, bản CSV 8.081 mã đã hiển thị, và các tệp ranh giới, đường, số nhà, địa danh trong `data/raw/`. Từ thư mục `backend`, thay đường dẫn sau bằng vị trí CSV thực tế.

```sh
uv run python -m pipelines.company_coverage --display ../data/exports/hanoi/Ho_so_hien_thi_Ha_Noi_8081.csv
uv run python -m pipelines.company_coverage --display ../data/exports/hanoi/Ho_so_hien_thi_Ha_Noi_8081.csv --apply
uv run python -m tests.accept_coverage
uv run python -m tests.accept_expansion
```

Lệnh đầu chạy thử. Chỉ lệnh có `--apply` thay tệp kết quả sau khi kiểm tra thành công. Nguồn đã khóa theo số dòng và phiên bản hiện tại. Khi thay danh bạ hoặc dữ liệu nguồn, cần kết xuất lại mốc gốc, cập nhật điều kiện kiểm tra cho phiên bản mới và dựng lại hai tệp. Hệ thống không tự đồng bộ khi người dùng sửa PostGIS.

### Quy tắc

- Đọc 13.249 điểm kinh doanh, 28.100 điểm địa chỉ và 62.320 POI bổ sung. Không dùng tin bất động sản làm vị trí doanh nghiệp. Giữ một quan sát khi địa chỉ chuẩn hóa và cặp tọa độ giống hệt. Không coi địa chỉ trích từ POI là xác nhận độc lập.
- Giữ số nhà, hậu tố, ngõ và ngách. Đối chiếu ranh xã/phường hiện hành và polygon cũ khi địa chỉ có quận/huyện. Tên địa bàn cũ cần duy nhất và có một quận/huyện trong danh bạ. Tệp cũ không có mã quận/huyện, chỉ có mã OSM. Khớp không gian này vẫn cần xác nhận.
- Giữ riêng hồ sơ nghi trùng. Với nhóm chưa hiển thị có tên và địa chỉ đầy đủ giống hệt, quan hệ trùng khép kín và không xung đột mã đăng ký, chỉ xét một đại diện. Không xóa dòng gốc. Cùng địa chỉ không đủ để hợp nhất công ty.
- Tách nhóm có địa bàn mâu thuẫn, nhiều vị trí cách nhau hơn 30 m hoặc mâu thuẫn với bằng chứng cũ. Mốc tòa nhà không được ghi đè đường hoặc lối vào mâu thuẫn. Nội suy chỉ dùng hai số nhà OSM chẵn/lẻ phù hợp, cùng bên theo quy ước đánh số, có giới hạn khoảng cách và hình học. Mốc ngõ phải nằm trên một tuyến liên tục, dài tối đa 120 m và cùng địa bàn.
- Điểm là chỉ số để ưu tiên kiểm tra, không phải xác suất đúng. 72 hồ sơ mới đạt ngưỡng 0,90. Mức trần cho tầng/phòng là 0,79, mốc tòa nhà 0,75, nội suy 0,60 và mốc ngõ 0,50. Không dùng các mốc này để khẳng định trụ sở, tính đối thủ hoặc nhu cầu đã xác minh.

### API cho người 1

- `GET /api/v1/expansion/summary` giữ số liệu 12 lớp gốc và thêm `coverage` khi có tệp. Dùng `coverage.views`, `coverage.wards`, `coverage.methods`, `coverage.held`. Thiếu tệp đối chiếu thì không hiện thẻ mới. Khi tệp lỗi, kiểm tra `coverage_error`.
- `GET /api/v1/expansion?layer=coverage` trả một mốc trên mỗi `site_id`. `layer=additional` chỉ trả các đề xuất mới và `layer=refinement` chỉ trả đề xuất thay mốc cũ. Lọc bằng `q`, `ward`, `record_id`, `bbox`, `min_score`, `batch`, `limit`, `offset`. Lọc điểm hoặc đợt sẽ loại các mốc gốc không có giá trị tương ứng.
- `verified` chỉ đúng ở nhóm `base`, mức V. Xem thêm `group`, `method`, `source_id`, `reference_name`, `reference_address`. Đếm cụm bằng tổng `count`, không đếm số nút. Bảng nội bộ `held` giữ mã, lý do và tham chiếu phục vụ kiểm tra sau.

## Rà soát theo đề bài

| Hạng mục | Bằng chứng đã có | Giới hạn và việc ưu tiên |
|---|---|---|
| Nền số và WeMap | Có lớp nền WeMap và nền nội bộ. Kiểm tra tương tác qua SDK với tài nguyên thử cục bộ | Chưa kiểm tra quyền đọc nền thật trong đợt này. Trước buổi trình bày cần chủ khóa xác nhận quyền |
| Việt Nam, Hà Nội và xã/phường | Tệp có 34 tỉnh/thành, 126 đơn vị cấp xã, toàn bộ có dân số năm 2025 | Không cộng dân số từ địa giới cũ. Chỉ có lớp chi tiết của Hà Nội |
| Đường và ngõ | Tệp OSM gốc có 208.148 đường. Ma trận ghi nhận đoạn đường tại 126 địa bàn, ngõ có tên tại 116 | Rà 10 địa bàn chưa có ngõ có tên. Đường cắt theo ranh có thể cho nhiều đoạn |
| POI | 14.729 POI ở tệp OSM gốc. Ma trận địa bàn đếm 14.723 điểm và đủ 126 xã/phường | Đối chiếu 6 điểm chênh lệch theo ID và hình học trước khi báo tổng. Không cộng thẳng nguồn mở rộng |
| Công ty | Có thể tra cứu địa chỉ, vị trí và nguồn đối chiếu riêng cho hồ sơ mới | 11.137 hồ sơ còn thiếu mốc, 691 thiếu địa chỉ. Ưu tiên xử lý xung đột và xác minh các mốc có đủ căn cứ |
| Trực quan và tìm kiếm | Cụm theo khung nhìn, lọc phường, tìm không dấu, mở chi tiết, so sánh 126 địa bàn | Nhãn mốc phải đi cùng bản đồ và số liệu khi thuyết trình |
| Hỗ trợ quyết định và nhu cầu | Có xếp hạng, so sánh vị trí và các chỉ báo dân số, POI, cạnh tranh, khả năng tiếp cận | Đây là ước lượng. Chưa có số liệu mua hàng để kiểm định nhu cầu. Có thể kiểm tra độ nhạy trọng số và đối chiếu giao dịch tổng hợp được phép sử dụng, không cần khảo sát |

Nguồn dùng nội bộ. Dữ liệu © OpenStreetMap contributors theo ODbL 1.0, ranh hiện hành từ Vietnamese Provinces Database, các quan sát Overture và nguồn khác theo giấy phép ở từng dòng. Không đưa tệp nguồn, SQLite, kết quả đối chiếu, khóa hoặc cấu hình môi trường lên Git.
