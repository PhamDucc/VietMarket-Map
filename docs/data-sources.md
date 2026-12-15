# Bảng đánh giá nguồn dữ liệu

**Cập nhật thương hiệu OSM ngày 15/12/2026:** phương pháp `osm-brand-tags-v1` đọc brand/brand:wikidata từ raw, giữ tag gốc/URL/thời điểm/checksum trong pois.brand_source, không suy chuỗi từ name. Nạp thử/lặp trên DB riêng nhận diện 22/141 cafe đã nạp trong phường và đệm 800 m, chuẩn bị 7 nhóm ID ứng viên; 119 cafe thiếu nhận diện bằng tag. Tỷ lệ này chỉ thuộc tập đã nạp, coverage vẫn partial. Cả 596 POI giữ nguyên ID và bằng chứng xác minh, không tự chuyển confirmed_open. Đã làm mới metadata chỉ số lưới; Q/A/C/D vẫn null theo chính sách thiếu dữ liệu. 151 test backend qua; DB dự án chưa thay đổi. Kiểm chứng nội bộ của Ánh và xác nhận hoạt động độc lập chưa thực hiện.

**Cập nhật API khách hàng ngày 15/12/2026:** `GET /api/v1/survey/summary?geo_code=` đã trả phường/ô tồn tại cùng trạng thái not_collected, sample_size=0, insufficient_sample=true và D null. Các trường nhu cầu/mong muốn/hành vi địa phương null kèm lý do; 8 chỉ tiêu thị trường nằm riêng trong reference_insights, giữ nguồn/kỳ/phạm vi/study_sample_size và mẫu số chưa xác nhận. Báo cáo không nội suy cho ô. Gọi thử app trên DB riêng cho phường/ô trả 200, mã sai 404; 135 test backend qua. Giao diện khách hàng chưa tích hợp; DB dự án chưa thay đổi.

**Cập nhật báo cáo thị trường ngày 15/12/2026:** đã đối chiếu PDF Q&Me nghiên cứu tháng 3/2026 tại Hà Nội và TP.HCM, trích 8 chỉ tiêu tổng hợp từ trang PDF 9, 11, 15; mô tả mẫu tại trang 2 và 6. Catalog `backend/pipelines/catalogs/market_reports_qandme_2026.json` khóa checksum, nguồn và ý nghĩa đơn vị. Đã nạp thử/lặp 8 bản ghi vào `market_insights` trên DB riêng `vmm_t03_test`. Cỡ mẫu nghiên cứu 200 người không phải số phiếu tại Cầu Giấy và không tự làm mẫu số mọi chỉ tiêu; không suy giá mỗi ly, mức sẵn lòng trả hoặc D theo ô từ chi tiêu. Mẫu số chưa xác nhận để NULL. Thời điểm nhập nguồn có 125 test backend qua; trạng thái API mới xem cập nhật phía trên. PDF gốc giữ trong raw, không đưa lên GitHub; điều khoản tái sử dụng chưa xác định.

**Cập nhật về đầu vào Q/A/C ngày 15/12/2026:** pipeline `grid-indicators` đã nạp thử 82 ô và 328 chỉ tiêu trên DB riêng `vmm_t03_test`; phương pháp `grid-inputs-rank-min-v1`. Q/A/C hiện đều NULL vì lớp POI/đường có coverage partial; 70 ô đủ dân số không có nghĩa đã đủ dữ liệu Q. D luôn NULL, số phiếu bằng 0, trạng thái not_collected. Số POI/khoảng cách tìm thấy trong metadata chỉ dùng đối soát khi thiếu coverage, không diễn giải thành thống kê đầy đủ. Đối thủ mới gồm amenity=cafe; khoảng cách đường chim bay, tìm gần nhất tối đa 800 m. 107 test backend qua; DB dự án chưa thay đổi.

**Cập nhật về nạp dân số tỉnh và API vùng ngày 15/12/2026:** đã đọc XLSX NSO năm 2025, lọc đúng 34 tỉnh, tách sáu vùng và dòng cả nước; chuẩn hóa nghìn người sang người bằng Decimal. Nạp thử/lặp trên DB riêng giữ 35 chỉ tiêu (34 tỉnh + VN dẫn xuất). Tổng tỉnh là 102.345.340 người, dòng cả nước nguồn 102.345.320 người, chênh +20 người được giữ để đối soát, chưa kết luận nguyên nhân. API tỉnh/VN dùng một kỳ chung, batch thiếu giữ NULL; không phân bổ dân số tỉnh xuống phường/ô. Chưa xác nhận trạng thái sơ bộ/chính thức hoặc điều khoản tái sử dụng nguồn NSO. DB dự án chưa thay đổi; 98 test backend qua.

**Cập nhật về nạp đường chính OSM ngày 15/12/2026:** parser đường đọc 10.167 way raw, nạp thử/lặp giữ 981 tuyến thuộc sáu loại đường đã chọn, MultiLineString hợp lệ. Raw thiếu timestamp từng tuyến nên observed_at=NULL; độ phủ vẫn partial. Đã bổ sung kiểm tra lỗi hình học và test đường ngoài phường; xem bàn giao nạp đường chính OSM (tài liệu cục bộ). Không coi số tuyến này là xác nhận đã thu đủ mọi đường quanh phường.

**Cập nhật về giới hạn phạm vi Cầu Giấy và nạp dữ liệu ngày 15/12/2026:** pipeline đã giới hạn theo mã phường và vùng đệm 800 m, nạp lặp không xóa dữ liệu ngoài phạm vi; xem bằng chứng giới hạn phạm vi Cầu Giấy và nạp dữ liệu (tài liệu cục bộ). Raw cũ nạp thử có coverage partial; Overpass tải lại bị lỗi. Raster Cầu Giấy có 15/491 ô nodata nên chỉ tiêu dân số phường để NULL, không dùng tổng ô còn lại làm dân số đầy đủ. Kết quả lịch sử WorldPop bên dưới chưa áp dụng quy tắc thiếu dữ liệu mới.

**Cập nhật về chuẩn hóa mã và ranh giới hành chính ngày 15/12/2026:** đã đối chiếu 34 mã tỉnh + phường Cầu Giấy `00166`, bổ sung loader `admin` và cây `VN` → tỉnh → phường. Xem bàn giao chuẩn hóa mã và ranh giới hành chính (tài liệu cục bộ) để biết nguồn, checksum, chênh lệch tên, cách chạy và giới hạn hiệu lực/diện tích hình học. Dữ liệu mới chỉ nạp trên DB riêng `vmm_t03_test`; các con số ngày 12/12 bên dưới là lịch sử, chưa phải kết quả nạp dữ liệu trong phạm vi Cầu Giấy. Nhóm hiện không thu khảo sát hoặc xác minh thực địa; các yêu cầu ấy trong bảng cũ vẫn chưa thực hiện.

Số liệu dưới đây lấy từ lần nạp ngày **12/12/2026**, khung bản đồ `BBOX=20.93,105.72,21.06,105.88` (khu vực Cầu Giấy, Thanh Xuân, Từ Liêm, Hà Đông, Hoàng Mai, Ba Đình, Hoàn Kiếm, Đống Đa, Hai Bà Trưng cũ). Ô ghi "chưa làm" nghĩa là chưa kiểm tra.

| Nguồn | Cấp địa lý nhỏ nhất | Kỳ dữ liệu | Giấy phép | Số bản ghi nạp được | Hạn chế đã thấy | Tự động hóa |
|---|---|---|---|---|---|---|
| OSM: ranh giới xã/phường | xã/phường (`admin_level=6`, phường mới sau sắp xếp 2025) | ngày nạp: 12/12/2026 | ODbL 1.0 | **39** xã/phường (37 phường, 2 xã) | `geo_code` đang là mã quan hệ OSM (`OSM-R…`), chưa phải mã hành chính chính thức; `parent_code`, `valid_from` còn trống. Diện tích lệch nhẹ so với nghị quyết (Phường Hà Đông 9,27 km² so với 9,00 km²) | `python -m pipelines.run osm` |
| OSM: quán cà phê | điểm | ngày nạp: 12/12/2026 | ODbL 1.0 | **1.259** điểm | 215 điểm (17%) không có tên; thiếu quán chưa được nhập lên OSM; xác minh mẫu 30 điểm: chưa làm | `python -m pipelines.run osm` |
| OSM: trường học | điểm | ngày nạp: 12/12/2026 | ODbL 1.0 | **744** điểm | 20 điểm không có tên; gộp chung trường phổ thông, cao đẳng, đại học | `python -m pipelines.run osm` |
| OSM: văn phòng | điểm | ngày nạp: 12/12/2026 | ODbL 1.0 | **1.054** điểm | 55 điểm không có tên; nhãn `office` được gắn thưa và không đều giữa các phường | `python -m pipelines.run osm` |
| OSM: giao thông (điểm dừng xe buýt, ga) | điểm | ngày nạp: 12/12/2026 | ODbL 1.0 | **1.502** điểm | 5 điểm không có tên; chưa có tần suất tuyến | `python -m pipelines.run osm` |
| WorldPop: dân số lưới 100 m (Global2 R2025A, constrained) | lưới 100 m, cộng theo ranh giới xã/phường | năm 2025 (ước tính từ mô hình) | CC BY 4.0 | **39/39** xã/phường, tổng ≈ 3.235.605 người | **Ước tính, không phải số kiểm đếm** (nhãn `modeled`). Sai lệch so với số trong nghị quyết sắp xếp: từ −36% đến +11% (xem bảng đối chiếu bên dưới) | `python -m pipelines.run worldpop` |
| Dân số nhập tay (số công bố) | theo nguồn | chưa làm | theo nguồn | 0 | Nếu nạp, số này được ưu tiên hơn WorldPop | `python -m pipelines.run population` |
| Khảo sát nhu cầu | - | - | - | chưa làm | Tuần 3 trở đi. Do thiếu lớp này nên mọi phường hiện có độ tin cậy "thấp" | - |

**Phạm vi điểm:** 4.559 điểm được tải theo khung chữ nhật, trong đó 220 điểm nằm ngoài 39 xã/phường đã nạp (ở rìa khung) nên không được tính vào thống kê theo phường.

## Đối chiếu dân số WorldPop với số liệu công bố

Số "công bố" là quy mô dân số ghi khi thành lập phường mới theo Nghị quyết 1656/NQ-UBTVQH15 (16/06/2025). Số này được tra qua các trang tổng hợp lại nghị quyết, **cần đối chiếu lại với văn bản gốc** trước khi trích vào báo cáo.

| Phường | WorldPop 2025 (ước tính) | Số công bố theo nghị quyết | Chênh lệch |
|---|---:|---:|---:|
| Hà Đông | 200.841 | 185.205 | +8% |
| Cầu Giấy | 82.567 | 74.516 | +11% |
| Hoàn Kiếm | 67.135 | 105.301 | −36% |

**Nhận xét:** WorldPop khá sát với số công bố ở các phường dân cư thông thường, nhưng ước tính thấp hẳn ở khu phố cổ đông đúc như Hoàn Kiếm. Vì vậy lớp dân số chỉ nên dùng để so sánh tương đối giữa các phường và phải luôn hiện nhãn "Ước tính". Nếu nhóm thu thập được số công bố của cả 39 phường thì nên nhập bằng `python -m pipelines.run population`; hệ thống sẽ tự ưu tiên số công bố.

## Xác minh mẫu điểm bán (bằng chứng cho nhận định "dữ liệu mở có thể thiếu")

Chưa làm. Cách làm: chọn ngẫu nhiên 30 quán cà phê trong dữ liệu, kiểm tra trên bản đồ hoặc đi thực địa, ghi lại trạng thái còn hoạt động / đã đóng / sai vị trí. Quán đã kiểm tra thì đánh dấu `verified = true` trong bảng `pois`.

## Ghi nguồn

- Ranh giới và điểm quan tâm: © OpenStreetMap contributors, giấy phép ODbL 1.0.
- Dân số: WorldPop (www.worldpop.org), School of Geography and Environmental Science, University of Southampton. Global2 R2025A, 100 m constrained, năm 2025. Giấy phép CC BY 4.0.
