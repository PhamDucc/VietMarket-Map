# Hà Nội · Nghiên cứu vị trí cà phê mang đi

## Phạm vi và cách đọc

Bản phân tích trong Studio dùng dữ liệu thứ cấp. Không phát phiếu. Điểm trường học, văn phòng và giao thông gợi ý bối cảnh sử dụng, không đo số khách. Việc người học cần mua giữa giờ, nhân viên ưu tiên đặt trước hay người đi lại muốn nhận nhanh là giả thuyết của nhóm. Không suy diễn sức mua theo phường.

| Nguồn | Giá trị sử dụng | Hạn chế |
|---|---|---|
| [iPOS.vn và Nestlé Professional, 2024](https://ipos.vn/thong-cao-bao-chi-ipos-vn-va-nestle-professional-cong-bo-bao-cao-thi-truong-kinh-doanh-am-thuc-tai-viet-nam-nam-2024/) | 52,3% ưu tiên dưới 35.000 đồng cho đồ uống. Dùng làm mốc so giá | Cấp Việt Nam và nhiều loại đồ uống |
| [Q&Me, tháng 8/2016](https://qandme.net/en/report/Vietnamese-preference-over-coffee-shops.html) | 489 người 16–39 tuổi tại Hà Nội và TP.HCM, gợi ý vai trò của thương hiệu và hương vị | Nguồn cũ, không dùng giá để dự báo |
| [Q&Me, nghiên cứu chuỗi, trang 17](https://cdn.qandme.net/1775534099_Cafe_chain_trend_analyzed_by_receipt_collection_040526.pdf#page=17) | Cân nhắc khẩu vị, sự thoải mái, vị trí | Mẫu khách chuỗi ở hai thành phố, không riêng cà phê mang đi |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | POI OSM, © OpenStreetMap contributors, ODbL | Độ phủ khác nhau theo địa bàn |
| Gói market_expansion.sqlite | Chỉ hai nhãn coffee_shop và cafe thuộc lớp food. Đối chiếu id với records để tra source, license, observed | Nhiều nguồn, có thể cùng cơ sở. Giữ bản nội bộ và kiểm tra quyền trước khi tái phân phối |
| Danh mục menu của dự án | 14 giá niêm yết. Truy vấn /api/v1/coffee/00166, xem prices[].urls và checked | Khác kích cỡ, kênh, chi nhánh. Không dùng làm giá thực trả |

## Đối chiếu và xếp hạng

Dùng địa giới 2025. Đếm theo mã bản ghi. So tên chuẩn hóa, cùng địa bàn và khoảng cách thẳng. Chỉ gộp chéo nguồn với một ứng viên trong 20 m khi khớp nguyên tên chuẩn hóa hoặc 15 m khi khớp phần tên đặc trưng sau khi bỏ từ chung như cà phê, coffee, cafe. Loại tên chung, tên ngắn và cụm nhập nhằng. Tín hiệu gần 35 m cần đối chiếu riêng. Chưa loại hết cửa hàng đổi tên, đóng cửa, khác cách viết hoặc nằm hai bên ranh giới. Đối chiếu lại trên nguồn trước khi chọn mặt bằng.

Xếp hạng thử nghiệm dùng lại mô hình quy mô, tiếp cận và cạnh tranh thấp của dự án, với số điểm cà phê đã đối chiếu. Nơi chưa ghi nhận điểm không được coi là cạnh tranh thấp. Thử từng trọng số tương đối ±20%. Giữ nguyên bảng OSM gốc để so sánh. Điểm phường khác số lượng theo ngành của Studio và điểm lưới.

## Kiểm chứng Cầu Giấy

Dùng luoi_250m.geojson và mau_chuoi.geojson từ cùng lần xuất. Mẫu chuỗi tách bằng tên trong cau_giay_grid.py. Chỉ dùng other_cafes của OSM để không đưa bản sao từ nguồn mới vào phép thử. Không ước lượng dân số từng ô. Đếm điểm giáo dục, giao thông, văn phòng và chợ trong bán kính thẳng 400 m quanh điểm đại diện. Tính cả POI ở bên kia ranh phường để giảm sai lệch vùng biên.

Loại ô nhỏ hơn 15.625 m² hoặc thiếu điểm hút khách. Trọng số giả định 60% tiếp cận và 40% ít cạnh tranh. Chia số điểm mỗi thành phần cho mức lớn nhất trong các ô đủ điều kiện, đảo chiều cạnh tranh. Ô dưới nửa diện tích chuẩn hoặc dưới 5 điểm hút khách có nhãn cảnh báo. Chọn 20% số ô đủ điều kiện làm tròn lên, giữ cả các ô đồng điểm tại ngưỡng. So tỷ lệ chuỗi thuộc nhóm này với tỷ trọng diện tích toàn phường. Mẫu nhỏ, vị trí chuỗi chỉ là chỉ báo, chưa có dữ liệu thành công kinh doanh.

## Vận hành

Chạy từ backend với bộ nguồn đầy đủ. Dùng python -m pipelines.outlet_index rồi python -m pipelines.coffee_sync. Kiểm tra bằng python -m tests.accept_coffee. Tệp coffee.json tách riêng để dùng offline. Backend kiểm tra thay đổi mỗi 120 giây khi tác vụ đồng bộ bật và có đủ nguồn trong pipelines/coffee_sync.py. Chỉ có ZIP thì dùng bản chụp. Sau khi đổi thuật toán cần chạy lại lệnh dựng. Dữ liệu thô và cấu hình nằm ngoài Git.

Máy chỉ có dữ liệu OSM và các tệp trong exports/hanoi thì chạy python -m pipelines.coffee_grid. Lệnh này ghi processed/coffee_grid.json, đủ cho lưới Cầu Giấy trên bản đồ và trong Studio, cùng cách tính với coffee_sync. Có coffee.json thì API dùng coffee.json. PDF và phần còn lại của chuyên đề vẫn cần gói đầy đủ.
