# Bảng đánh giá nguồn dữ liệu

Bản Hà Nội sử dụng các nguồn, kỳ và giới hạn nêu trong [báo cáo thứ cấp](research-hanoi.md) và [bộ dữ liệu](person-two.md). Các phương án khảo sát và nguồn bên dưới là tài liệu tham khảo.

## Nguồn đang dùng, cập nhật 27/12/2026

| Nguồn | Cấp nhỏ nhất | Kỳ | Giấy phép | Số bản ghi | Hạn chế |
|---|---|---|---|---:|---|
| OpenStreetMap qua Geofabrik | điểm, đường | 18/12/2026 | ODbL 1.0 | 14.729 điểm; 208.148 đường | Thiếu quán chưa được nhập |
| Overture Maps, bản 2026-12-16 | điểm | cập nhật nguồn 12/2026 | CDLA-Permissive-2.0, CC0, Apache-2.0 | 95.545 điểm sau lọc | Phần lớn từ trang Facebook của cơ sở; chưa xác minh, có thể đã đóng cửa |
| AllThePlaces, bản 2026-12-12 | điểm | 12/2026 | CC0-1.0 | 703 điểm mới, 1.322 điểm trùng Overture | Circle K, WinMart, Techcombank, Bưu điện, Trung Nguyên, Pizza Hut; lấy từ website chính hãng |
| Đề án sắp xếp Hà Nội 2025 | xã/phường | 2025 | Tham chiếu | 126 | Không phải số thống kê |
| Cục Thống kê, dân số trung bình | tỉnh | 2025 | Số liệu công bố | 34 tỉnh và cả nước | Tệp xuất không ghi sơ bộ hay chính thức; không chia xuống phường |
| Vietnamese Provinces Database 5.2.0 | xã/phường | VN-2025 | MIT | 161 địa bàn | Ranh giới đã đơn giản hóa |

Cách nạp Overture và dân số tỉnh: [market-expansion.md](market-expansion.md).

## Lần nạp cũ ngày 12/12/2026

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

Không đi thực địa; thay bằng [đối chiếu trực tuyến](doi-chieu-truc-tuyen.md): 464/1.277 quán OSM có tên được nguồn khác ghi cùng tên trong 80 m. Không gọi kết quả này là đã xác minh.

Nếu sau này đi được: phiếu 30 quán chọn ngẫu nhiên (15 OpenStreetMap, 15 Overture) và lệnh nạp đã có: xem [thuc-dia.md](thuc-dia.md). Khi nạp, quán OSM còn mở và đúng chỗ được đánh dấu `verified = true` trong bảng `pois`.

## Ghi nguồn

- Ranh giới và điểm quan tâm: © OpenStreetMap contributors, giấy phép ODbL 1.0.
- Dân số: WorldPop (www.worldpop.org), School of Geography and Environmental Science, University of Southampton. Global2 R2025A, 100 m constrained, năm 2025. Giấy phép CC BY 4.0.
