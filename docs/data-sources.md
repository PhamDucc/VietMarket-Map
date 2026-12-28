# Bảng đánh giá nguồn dữ liệu

Cập nhật 28/12/2026. Số bản ghi đếm trực tiếp trong database, trong gói dữ liệu của nhóm và trên [trang thật](https://vietmarketmap.vercel.app).

**Mức phù hợp**

- **Mức 1**: dùng để tính điểm hoặc làm lớp chính trên bản đồ.
- **Mức 2**: chỉ dùng tham khảo, đối chiếu hoặc làm bối cảnh.
- **Nội bộ**: chưa rõ quyền phát hành lại, không đưa lên trang công khai và không đưa vào Git.

## 1. Nguồn chính

| Nguồn | Cấp nhỏ nhất | Kỳ | Phương pháp | Giấy phép | Tự động hóa | Độ phủ | Phù hợp |
|---|---|---|---|---|---|---|---|
| [OpenStreetMap](https://www.openstreetmap.org/copyright) qua Geofabrik | điểm, đoạn đường | bản chụp 18/12/2026 | Cộng đồng đóng góp | ODbL 1.0 | Có lệnh trích và nạp | 14.729 điểm, 208.148 đoạn đường; 126/126 xã/phường có điểm | Mức 1. Thiếu quán chưa ai nhập: 55 xã/phường chưa ghi quán cà phê nào |
| [Đề án sắp xếp Hà Nội 2025](https://cdn.thuvienphapluat.vn/uploads/DanLuat-BanAn/2025/3/danh-muc-dvhc-du-kien.pdf) | xã/phường | 2025 | Số ghi trong đề án hành chính | Văn bản công bố, dẫn nguồn | Nạp từ tệp đã chuẩn bị | 126/126 xã/phường | Mức 1, nhãn "tham chiếu"; không phải số thống kê |
| [Cục Thống kê](https://www.nso.gov.vn/so-lieu-thong-ke/), dân số trung bình | tỉnh | 2025 | Thống kê nhà nước | Số liệu công bố, dẫn nguồn | Tải tay, nạp bằng lệnh | 34 tỉnh và cả nước | Mức 1 ở cấp tỉnh. Tệp không ghi sơ bộ hay chính thức; không chia xuống phường |
| [Vietnamese Provinces Database 5.2.0](https://github.com/thanglequoc/vietnamese-provinces-database/releases/tag/v5.2.0) | xã/phường | sau sắp xếp 2025 | Dự án cộng đồng | MIT | Có lệnh nạp | 161 địa bàn: cả nước, 34 tỉnh, 126 xã/phường | Mức 1. Ranh giới đã đơn giản hóa, không dùng cho địa chính |
| Overture Maps | điểm | bản 2026-12-16 | Gộp từ Meta, Foursquare, Microsoft và nguồn khác | CDLA-Permissive-2.0, Apache-2.0, CC0 | Có lệnh dựng lại | 97.699 bản ghi trong gói của nhóm | Mức 2. Phần lớn từ trang Facebook của cơ sở, có thể đã đóng cửa |
| WeMap | theo yêu cầu | lúc gọi | Dịch vụ bản đồ | Theo điều khoản WeMap, dùng bằng khóa của nhóm | Gọi trực tiếp từ trình duyệt | Nền bản đồ, tìm địa chỉ, địa chỉ gần điểm, chỉ đường ô tô | Mức 1 cho hiển thị. Không dùng làm số liệu tính điểm |

Đi bộ, xe máy và vùng phục vụ dùng mạng đường OpenStreetMap, không phải WeMap.

## 2. Gói thị trường mở rộng của nhóm

Tệp `market_expansion.sqlite` ghép hai đợt thu thập: 80.416 và 35.032 bản ghi. Tổng 115.448 bản ghi, 105.995 có tọa độ. **Chưa bản ghi nào được xác minh**; sau khi gộp trùng còn 69.543 điểm kinh doanh, trong đó 7.601 điểm cà phê.

| Nguồn | Nội dung | Số bản ghi | Giấy phép | Trên trang thật | Phù hợp |
|---|---|---:|---|---|---|
| Overture: Meta | điểm kinh doanh | 93.931 | CDLA-Permissive-2.0 | Có | Mức 2 |
| Overture: Foursquare | điểm kinh doanh | 1.453 | Apache-2.0 | Có | Mức 2 |
| Overture: Microsoft | điểm kinh doanh | 1.363 | CDLA-Permissive-2.0 | Có | Mức 2 |
| Overture: AllThePlaces | cửa hàng chuỗi | 873 | CC0-1.0 | Có | Mức 2 |
| Overture: Uberall, PinMeTo | cửa hàng chuỗi | 79 | CDLA-Permissive-2.0 | Có | Mức 2 |
| OpenStreetMap qua Geofabrik (gói ghi ngày 24/12/2026) | điểm kinh doanh | 5.970 | ODbL 1.0 | Có | Mức 2 |
| Cục Thống kê, TTXVN | chỉ số kinh tế toàn thành phố | 3 | Số liệu công bố, dẫn nguồn | Có | Mức 2 |
| TiniX Vietnam Real Estate | giá bán, không có tọa độ | 8.710 | CC BY-NC 4.0, cấm dùng thương mại | Không | Nội bộ |
| Bộ dữ liệu `dotiendat711/real-estate-batdongsan.com.vn` trên Hugging Face | giá bán, giá thuê | 1.508 | Ghi "other", chưa rõ quyền | Không | Nội bộ |
| OfficeSpace.vn | giá thuê | 1.188 | Chưa xác minh quyền phát hành lại | Không | Nội bộ |
| Maison Office | giá thuê, không có tọa độ | 370 | Chưa xác minh quyền phát hành lại | Không | Nội bộ |

- Trang thật có 103.672 bản ghi. Gói tải lên được tạo bằng `--cong-khai`, tự bỏ giá thuê, giá bán và danh bạ công ty.
- Máy không có gói của nhóm có thể dựng lại từ dữ liệu mở; bản đó có số bản ghi khác. Xem [market-expansion.md](market-expansion.md).
- Đối chiếu trực tuyến: 464/1.277 quán OSM có tên được nguồn khác ghi cùng tên trong 80 m. Đây không phải xác minh thực địa. Xem [doi-chieu-truc-tuyen.md](doi-chieu-truc-tuyen.md).

## 3. Danh bạ công ty

| Nguồn | Cấp nhỏ nhất | Kỳ | Phương pháp | Quyền sử dụng | Tự động hóa | Độ phủ | Phù hợp |
|---|---|---|---|---|---|---|---|
| [Cổng Hà Nội](https://hanoi.gov.vn/thong-tin-doanh-nghiep) và [danh sách khu công nghiệp HHTIP](https://hhtip.hanoi.gov.vn/vi/du-lieu-mo/thong-tin-du-lieu-danh-sach-doanh-nghiep-hoat-dong-tai-cac-khu-cong-nghiep-thanh-pho-ha-noi-6.html) | địa chỉ đăng ký | 20/12/2026 | Danh bạ do cơ quan nhà nước công bố | Công khai để tra cứu; chưa xác lập quyền phát hành lại cả danh bạ | Có lệnh nạp, vị trí cần duyệt | 19.468 hồ sơ; 10.329 có mốc trên bản đồ, 51 đã duyệt | Nội bộ |

Địa chỉ đăng ký không chắc là nơi kinh doanh. Trang thật không có lớp này. Các mức tin cậy của vị trí: [company-map.md](company-map.md).

## 4. Nguồn về khách hàng và giá

Nhóm không phát phiếu khảo sát. Số liệu được đọc và chép tay từ tài liệu công bố; không nguồn nào đại diện riêng cho phường Cầu Giấy.

| Nguồn | Phạm vi | Kỳ | Phương pháp | Dùng để | Điều khoản | Phù hợp |
|---|---|---|---|---|---|---|
| [iPOS.vn và Nestlé Professional](https://ipos.vn/thong-cao-bao-chi-ipos-vn-va-nestle-professional-cong-bo-bao-cao-thi-truong-kinh-doanh-am-thuc-tai-viet-nam-nam-2024/) | cả nước | 2024 | Khảo sát do đơn vị phát hành công bố | Mốc giá chính: 52,3% ưu tiên đồ uống dưới 35.000đ | Thông cáo báo chí, trích số và dẫn nguồn | Mức 2 |
| [iPOS.vn và Nestlé Professional](https://ipos.vn/ipos-vn-va-nestle-professional-cong-bo-bao-cao-thi-truong-kinh-doanh-am-thuc-tai-viet-nam-6-thang-dau-nam-2026/) | cả nước | nửa đầu 2026 | Như trên, câu hỏi khác | Chỉ làm bối cảnh: 29,44% dưới 35.000đ | Như trên | Mức 2 |
| [Q&Me](https://qandme.net/en/report/Vietnamese-preference-over-coffee-shops.html) | Hà Nội và TP.HCM | 8/2016 | 489 người, 16–39 tuổi | Lý do chọn quán | Không thấy điều khoản dùng lại trên trang chủ và trang báo cáo (xem 28/12/2026) | Mức 2, nguồn cũ |
| [Q&Me, nghiên cứu chuỗi](https://cdn.qandme.net/1775534099_Cafe_chain_trend_analyzed_by_receipt_collection_040526.pdf) | Hà Nội và TP.HCM, 5 chuỗi | 3/2026 | Phân tích hóa đơn, 200 người | Chi tiêu, trải nghiệm | Như trên; chỉ trích số, không đăng lại tệp | Mức 2 |
| Foody | 6 quán ở Hà Nội, 4 quán cùng chuỗi | điểm lúc xem | Mẫu thuận tiện; chép tay điểm 5 tiêu chí | Gợi ý điều khách quan tâm | **Chưa đọc được bản hiện hành**, xem mục 5 | Mức 2, cần nhóm quyết định |
| Thực đơn công khai của 5 thương hiệu | giá niêm yết | lúc xem | Chép tay 14 mức giá | So với mốc 35.000đ | Trích số, dẫn nguồn | Mức 2 |
| [VTV](https://vtv.vn/cong-nghe/tra-sua-van-la-do-uong-duoc-dat-hang-truc-tuyen-nhieu-nhat-20220429074758949.htm), [Thanh Niên](https://thanhnien.vn/top-5-do-uong-tren-gojek-khien-thuc-khach-me-met-185230922141936989.htm) | ứng dụng đặt món | quý I/2022; nửa đầu 2023 | Báo chí dẫn số của ứng dụng | Đồ uống được đặt nhiều | Dẫn nguồn, không chép bài | Mức 2 |

Đường dẫn từng quán, từng con số và giới hạn: [customer-study.md](customer-study.md), [coffee-study.md](coffee-study.md).

## 5. Rủi ro về quyền sử dụng

| Nguồn | Vấn đề | Đang xử lý |
|---|---|---|
| Foody | Trang điều khoản từ chối truy cập tự động (mã 403, ngày 28/12/2026). Kết quả tìm kiếm cho thấy có bản điều khoản hạn chế sao chép và dùng vào mục đích thương mại; chưa đối chiếu được với bản hiện hành. Trang thật có gói trả phí và đang hiện điểm của 6 quán | Không chép nội dung bình luận hay tên người dùng. **Nhóm cần mở điều khoản bằng trình duyệt rồi quyết định giữ hay ẩn** |
| Giá thuê, giá bán | Có nguồn cấm dùng thương mại, có nguồn chưa rõ quyền | Không đưa lên trang thật |
| Danh bạ công ty | Chưa xác lập quyền phát hành lại; có thể chứa thông tin cá nhân | Không đưa lên trang thật, chờ nhóm quyết định |
| OpenStreetMap | ODbL yêu cầu ghi nguồn và chia sẻ lại cơ sở dữ liệu phái sinh theo cùng giấy phép | Ghi "© OpenStreetMap contributors" trên bản đồ và trong tệp xuất |

## 6. Nguồn đã thử, hiện không dùng

Lần nạp ngày 12/12/2026 chỉ phủ 39 xã/phường quanh nội thành, dùng ranh giới và điểm OSM tải theo khung chữ nhật. Dữ liệu đó đã được thay bằng các nguồn ở mục 1.

**WorldPop** (Global2 R2025A, lưới 100 m, năm 2025, CC BY 4.0) là dân số ước tính từ mô hình. So với quy mô ghi khi lập phường theo Nghị quyết 1656/NQ-UBTVQH15, tra qua trang tổng hợp nên cần đối chiếu văn bản gốc trước khi trích:

| Phường | WorldPop 2025 | Theo nghị quyết | Chênh lệch |
|---|---:|---:|---:|
| Hà Đông | 200.841 | 185.205 | +8% |
| Cầu Giấy | 82.567 | 74.516 | +11% |
| Hoàn Kiếm | 67.135 | 105.301 | −36% |

Sai lệch lớn ở khu phố cổ là lý do hệ thống dùng số của đề án thay cho WorldPop.

## 7. Ghi nguồn khi trích dẫn

- Điểm, đường: © OpenStreetMap contributors, ODbL 1.0.
- Ranh giới: Vietnamese Provinces Database 5.2.0, MIT.
- Dân số xã/phường: Đề án sắp xếp đơn vị hành chính Hà Nội năm 2025, số tham chiếu.
- Dân số tỉnh: Cục Thống kê, dân số trung bình năm 2025.
- Điểm kinh doanh mở rộng: Overture Maps Foundation, bản 2026-12-16, kèm OpenStreetMap.
- Nền bản đồ, tìm địa chỉ, chỉ đường ô tô: © WeMap.
- WorldPop, nếu nhắc tới phép so sánh ở mục 6: WorldPop, University of Southampton, CC BY 4.0.
