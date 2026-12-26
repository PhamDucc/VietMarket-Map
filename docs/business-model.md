# Mô hình kinh doanh · VietMarket Map

Tài liệu tóm tắt mô hình kinh doanh đề xuất cho **VietMarket Map** dưới dạng **Business Model Canvas** dựa trên năng lực thực tế của sản phẩm thí điểm tại Hà Nội (126 xã, phường VN-2025 và thí điểm lưới 250 m tại phường Cầu Giấy). Mọi yếu tố thương mại trong tài liệu là **giả định cần kiểm chứng**; tài liệu **không ấn định mức giá, không ước đoán doanh thu, chi phí hay tỷ suất lợi nhuận** khi chưa có dữ liệu khảo sát thực tế.

---

## 1. Định vị sản phẩm

VietMarket Map là công cụ **sàng lọc địa bàn và mặt bằng sơ bộ** cho ngành bán lẻ/F&B (thí điểm sâu với cà phê mang đi), giúp người ra quyết định khoanh vùng khu vực đáng khảo sát trước khi đi thực địa bằng cách kết hợp địa giới/dân số 2025, POI nguồn mở, danh bạ doanh nghiệp công khai, mạng lưới đường–ngõ và giá niêm yết tham khảo.

Sản phẩm định vị rõ vai trò **hỗ trợ ra quyết định có minh bạch độ tin cậy** — không thay thế khảo sát thực địa, không dự báo doanh thu cửa hàng và không bảo đảm pháp lý mặt bằng.

---

## 2. Business Model Canvas (tóm gọn)

| Khối Canvas | Nội dung cụ thể theo năng lực sản phẩm hiện tại |
|---|---|
| **1. Phân khúc khách hàng** *(Customer Segments)* | • **Cá nhân & hộ kinh doanh chuẩn bị mở quán** (cà phê mang đi, đồ uống, bán lẻ nhỏ) cần khoanh vùng nhanh tại Hà Nội.<br>• **Đội phát triển mặt bằng của chuỗi F&B / bán lẻ vừa và nhỏ** cần so sánh nhiều phương án bán kính và đối chiếu mật độ đối thủ.<br>• **Đơn vị tư vấn mở quán, môi giới mặt bằng thương mại và nhóm nghiên cứu thị trường** cần dữ liệu tổng hợp theo 126 xã/phường và báo cáo PDF/Excel. |
| **2. Giải pháp giá trị** *(Value Propositions)* | • **Rút ngắn thời gian khoanh vùng sơ bộ:** xem tập trung dân số, đối thủ, điểm hút khách, mạng ngõ và giá niêm yết thay vì tự ghép nhiều bảng rời.<br>• **Minh bạch nguồn và độ tin cậy:** tách bạch dữ liệu đã duyệt (`V`) với mốc tham khảo, gắn cờ độ ổn định thứ hạng `±20%` và ghi rõ giới hạn.<br>• **Chủ động ngoại tuyến & dễ chia sẻ:** hoạt động ổn định trên bản đồ SVG nội bộ không phụ thuộc quota bản đồ ngoài; lưu phương án và xuất nhanh báo cáo PDF/Excel. |
| **3. Kênh tiếp cận** *(Channels)* | • Ứng dụng web tự phục vụ (Bản đồ + Studio) và các bản báo cáo PDF/Excel dùng để chia sẻ nội bộ.<br>• Cộng đồng khởi nghiệp F&B, hội nhóm tìm mặt bằng kinh doanh, đối tác đào tạo/tư vấn vận hành quán và kênh giới thiệu trực tiếp (B2B). |
| **4. Quan hệ khách hàng** *(Customer Relationships)* | • **Tự phục vụ (self-service)** thông qua giao diện trực quan, chú thích giới hạn rõ ràng và kịch bản hướng dẫn sử dụng.<br>• **Hỗ trợ theo nhu cầu** cho nhóm khách hàng chuỗi/tổ chức (hướng dẫn nạp dữ liệu đơn hàng tổng hợp nội bộ để hiệu chuẩn, cấu hình báo cáo). |
| **5. Dòng doanh thu** *(Revenue Streams — giả định, chưa định giá)* | • **Gói cơ bản / dùng thử:** truy cập giới hạn phạm vi trên bản đồ nội bộ và tổng quan địa bàn để tạo trải nghiệm trước.<br>• **Thuê bao định kỳ (SaaS):** mở rộng so sánh nhiều phương án, xuất báo cáo PDF/Excel, cập nhật dữ liệu định kỳ và hiệu chuẩn bằng số đơn tổng hợp của chính khách hàng.<br>• **Dịch vụ B2B theo dự án:** chuẩn hóa bộ dữ liệu riêng, bổ sung khảo sát thực địa hoặc tích hợp API nội bộ.<br>*(Chưa ấn định mức giá hay dự báo doanh thu vì chưa khảo sát mức sẵn lòng trả.)* |
| **6. Tài nguyên chính** *(Key Resources)* | • Pipeline làm sạch, chuẩn hóa địa giới VN-2025, khử trùng đa nguồn và phân tầng độ tin cậy dữ liệu (PostGIS + các bản chụp SQLite).<br>• Tập dữ liệu mở tuân thủ giấy phép (OSM ODbL, Overture Maps, thống kê công khai) và bộ công cụ đối chiếu địa chỉ/ngõ Hà Nội.<br>• Hệ thống mã nguồn ứng dụng (FastAPI, bản đồ nội bộ, Studio phân tích và xuất PDF/Excel). |
| **7. Hoạt động chính** *(Key Activities)* | • Thu thập hợp pháp, đối chiếu, khử trùng và cập nhật dữ liệu định kỳ; kiểm định tự động tính toàn vẹn địa giới và độ phủ.<br>• Hiệu chuẩn công thức chấm điểm với dữ liệu thực tế (đơn hàng tổng hợp ẩn danh, kết quả kiểm chứng thực địa) và bổ sung các lớp dữ liệu còn thiếu (giá thuê mặt bằng chuẩn hóa, lưu lượng).<br>• Vận hành hệ thống ổn định, quản lý hạn mức bản đồ ngoài và tuân thủ nguyên tắc không thu thập dữ liệu cá nhân. |
| **8. Đối tác chính** *(Key Partners)* | • Hệ sinh thái dữ liệu mở (**OpenStreetMap**, **Overture Maps Foundation**) và các cơ quan công bố số liệu thống kê (tuân thủ ghi nguồn và điều khoản giấy phép).<br>• Nhà cung cấp hạ tầng bản đồ/geocoding trực tuyến (như **WeMap** khi ký kết quyền sử dụng và hạn mức thương mại phù hợp).<br>• Đối tác bất động sản thương mại, chuỗi F&B hoặc đơn vị khảo sát thực địa cung cấp dữ liệu kiểm chứng. |
| **9. Cơ cấu chi phí** *(Cost Structure — theo hạng mục, không ước đoán số tiền)* | • Hạ tầng máy chủ, cơ sở dữ liệu PostGIS, lưu trữ bản chụp và sao lưu.<br>• Chi phí bản quyền/hạn mức dịch vụ bản đồ trực tuyến và geocoding (khi bật chế độ trực tuyến thay vì bản đồ nội bộ).<br>• Nhân lực kỹ thuật dữ liệu, phát triển sản phẩm, kiểm duyệt thủ công các trường hợp chờ đối chiếu và chi phí khảo sát thực địa. |

---

## 3. Các giả định cốt lõi cần kiểm chứng

| Mã | Giả định | Rủi ro nếu giả định sai | Cách kiểm chứng thực tế |
|---|---|---|---|
| **G1** | Chủ quán và đội mở điểm sẵn sàng dùng công cụ sàng lọc dữ liệu trước khi đi khảo sát thực địa. | Người dùng vẫn chọn mặt bằng chủ yếu theo môi giới/cảm tính, tỷ lệ quay lại thấp. | Phỏng vấn sâu nhóm khách hàng mục tiêu; đo tỷ lệ hoàn thành quy trình lọc → lưu phương án → xuất PDF trong giai đoạn thử nghiệm. |
| **G2** | Độ chính xác sàng lọc mang lại giá trị rõ rệt hơn chọn ngẫu nhiên theo diện tích. | Kết quả thí điểm hiện tại trên lưới 250 m Cầu Giấy mới đạt **1/10 điểm chuỗi trong nhóm 17 ô đầu (23,3% diện tích)** — chưa vượt mốc diện tích. | Bổ sung các tín hiệu quyết định hơn (mặt tiền, giá thuê mặt bằng thực tế, lưu lượng người qua lại, dữ liệu đơn hàng tổng hợp) rồi kiểm chứng lại trên mẫu độc lập lớn hơn trước khi thương mại hóa tính năng chấm điểm. |
| **G3** | Khách hàng sẵn sàng trả phí cho gói thuê bao hoặc báo cáo theo dự án ở mức bù đắp được chi phí dữ liệu và vận hành. | Không đạt điểm hòa vốn nếu nhóm quán nhỏ chỉ dùng bản miễn phí. | Thực hiện khảo sát mức sẵn lòng trả (WTP) trực tiếp với chủ quán và đội phát triển mặt bằng; không suy diễn WTP phần mềm từ giá đồ uống. |
| **G4** | Khách hàng chuỗi sẵn sàng cung cấp dữ liệu tổng đơn theo xã/tháng (ẩn danh) để hiệu chuẩn chỉ số nhu cầu. | Hệ thống thiếu nhãn thực tế để nâng độ tin cậy mô hình ngoài tín hiệu POI mở. | Thử nghiệm cơ chế nhập tổng đơn cục bộ (Spearman) với một vài đối tác thí điểm, cam kết không lưu dữ liệu cá nhân hay bí mật kinh doanh. |
| **G5** | Điều khoản sử dụng của các nguồn dữ liệu mở và nhà cung cấp bản đồ phù hợp với mô hình phân phối thương mại. | Phát sinh vướng mắc tuân thủ giấy phép (ví dụ nghĩa vụ chia sẻ tương tự của ODbL khi tạo dữ liệu phái sinh, hoặc điều khoản quota API bản đồ). | Rà soát pháp lý riêng từng nguồn dữ liệu (tách rõ lớp phái sinh, ghi nguồn đầy đủ) và ký thỏa thuận hạn mức chính thức trước khi bật dịch vụ trực tuyến cho khách hàng. |

---

## 4. Nguyên tắc tuân thủ và đạo đức dữ liệu

- **Không thu thập hay thương mại hóa dữ liệu cá nhân:** Không lưu số điện thoại cá nhân, CCCD hay lịch sử giao dịch từng khách hàng; chỉ tiếp nhận số liệu tổng hợp cấp xã/tháng do người dùng tự nhập để tính toán cục bộ.
- **Trung thực về giới hạn phân tích:** Mọi màn hình và báo cáo luôn hiển thị nguồn gốc, thời điểm chụp, trạng thái chưa xác minh và khuyến cáo kiểm chứng thực địa — không dùng điểm thử nghiệm để cam kết doanh số hay hiệu quả đầu tư.
- **Tuân thủ giấy phép nguồn mở:** Duy trì ghi công bắt buộc (`© OpenStreetMap contributors, ODbL`, Overture Maps và các nguồn thống kê thứ cấp) trên giao diện và tệp xuất báo cáo.
