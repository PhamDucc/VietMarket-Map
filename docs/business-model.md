# Mô hình kinh doanh · VietMarket Map

Tài liệu tóm tắt mô hình kinh doanh đề xuất cho **VietMarket Map** dưới dạng **Business Model Canvas** dựa trên năng lực thực tế của sản phẩm thí điểm tại Hà Nội (126 xã, phường VN-2025 và thí điểm lưới 250 m tại phường Cầu Giấy). Mọi yếu tố thương mại trong tài liệu là **giả định cần kiểm chứng**; giá gói do nhóm chốt ngày 27/12/2026, **chưa kiểm chứng với khách hàng**, chi phí tính từ bảng giá công khai (mục 5), và tài liệu **không dự báo doanh thu hay lợi nhuận** vì chưa có dữ liệu bán hàng.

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
| **5. Dòng doanh thu** *(Revenue Streams)* | • **Miễn phí:** bản đồ, hồ sơ, xếp hạng; 5 lượt công cụ chọn vị trí mỗi ngày, lưu 1 dự án.<br>• **Pro, 149.000 đ cho 30 ngày, không tự gia hạn:** không giới hạn lượt và dự án, đổi trọng số, so sánh mặt bằng, xuất PDF/Excel/CSV.<br>• **Doanh nghiệp, liên hệ:** như Pro, thêm hỗ trợ riêng cho chuỗi; chưa mở bán.<br>*(Giá chưa được khách hàng kiểm chứng.)* |
| **6. Tài nguyên chính** *(Key Resources)* | • Pipeline làm sạch, chuẩn hóa địa giới VN-2025, khử trùng đa nguồn và phân tầng độ tin cậy dữ liệu (PostGIS + các bản chụp SQLite).<br>• Tập dữ liệu mở tuân thủ giấy phép (OSM ODbL, Overture Maps, thống kê công khai) và bộ công cụ đối chiếu địa chỉ/ngõ Hà Nội.<br>• Hệ thống mã nguồn ứng dụng (FastAPI, bản đồ nội bộ, Studio phân tích và xuất PDF/Excel). |
| **7. Hoạt động chính** *(Key Activities)* | • Thu thập hợp pháp, đối chiếu, khử trùng và cập nhật dữ liệu định kỳ; kiểm định tự động tính toàn vẹn địa giới và độ phủ.<br>• Hiệu chuẩn công thức chấm điểm với dữ liệu thực tế (đơn hàng tổng hợp ẩn danh, kết quả kiểm chứng thực địa) và bổ sung lớp dữ liệu còn thiếu (lưu lượng).<br>• Vận hành hệ thống ổn định, quản lý hạn mức bản đồ ngoài và tuân thủ nguyên tắc không thu thập dữ liệu cá nhân. |
| **8. Đối tác chính** *(Key Partners)* | • Hệ sinh thái dữ liệu mở (**OpenStreetMap**, **Overture Maps Foundation**) và các cơ quan công bố số liệu thống kê (tuân thủ ghi nguồn và điều khoản giấy phép).<br>• Nhà cung cấp hạ tầng bản đồ/geocoding trực tuyến (như **WeMap** khi ký kết quyền sử dụng và hạn mức thương mại phù hợp).<br>• Đối tác bất động sản thương mại, chuỗi F&B hoặc đơn vị khảo sát thực địa cung cấp dữ liệu kiểm chứng. |
| **9. Cơ cấu chi phí** *(Cost Structure — số tiền ở mục 5)* | • Hạ tầng máy chủ, cơ sở dữ liệu PostGIS, lưu trữ bản chụp và sao lưu.<br>• Chi phí bản quyền/hạn mức dịch vụ bản đồ trực tuyến và geocoding (khi bật chế độ trực tuyến thay vì bản đồ nội bộ).<br>• Nhân lực kỹ thuật dữ liệu, phát triển sản phẩm, kiểm duyệt thủ công các trường hợp chờ đối chiếu và chi phí khảo sát thực địa. |

---

## 3. Các giả định cốt lõi cần kiểm chứng

| Mã | Giả định | Rủi ro nếu giả định sai | Cách kiểm chứng thực tế |
|---|---|---|---|
| **G1** | Chủ quán và đội mở điểm sẵn sàng dùng công cụ sàng lọc dữ liệu trước khi đi khảo sát thực địa. | Người dùng vẫn chọn mặt bằng chủ yếu theo môi giới/cảm tính, tỷ lệ quay lại thấp. | Đo tỷ lệ hoàn thành quy trình lọc → lưu phương án → xuất PDF trong giai đoạn thử nghiệm. |
| **G2** | Độ chính xác sàng lọc mang lại giá trị rõ rệt hơn chọn ngẫu nhiên theo diện tích. | Kết quả thí điểm hiện tại trên lưới 250 m Cầu Giấy mới đạt **1/10 điểm chuỗi trong nhóm 17 ô đầu (23,3% diện tích)** — chưa vượt mốc diện tích. | Bổ sung các tín hiệu quyết định hơn (mặt tiền, lưu lượng người qua lại, dữ liệu đơn hàng tổng hợp) rồi kiểm chứng lại trên mẫu độc lập lớn hơn trước khi thương mại hóa tính năng chấm điểm. |
| **G3** | Khách hàng sẵn sàng trả phí cho gói thuê bao hoặc báo cáo theo dự án ở mức bù đắp được chi phí dữ liệu và vận hành. | Không đạt điểm hòa vốn nếu nhóm quán nhỏ chỉ dùng bản miễn phí. | Đo tỷ lệ mở trang giá, mua và mua lại trên trang thật (mục 7); không suy diễn mức sẵn lòng trả từ giá đồ uống. |
| **G4** | Khách hàng chuỗi sẵn sàng cung cấp dữ liệu tổng đơn theo xã/tháng (ẩn danh) để hiệu chuẩn chỉ số nhu cầu. | Hệ thống thiếu nhãn thực tế để nâng độ tin cậy mô hình ngoài tín hiệu POI mở. | Thử nghiệm cơ chế nhập tổng đơn cục bộ (Spearman) với một vài đối tác thí điểm, cam kết không lưu dữ liệu cá nhân hay bí mật kinh doanh. |
| **G5** | Điều khoản sử dụng của các nguồn dữ liệu mở và nhà cung cấp bản đồ phù hợp với mô hình phân phối thương mại. | Phát sinh vướng mắc tuân thủ giấy phép (ví dụ nghĩa vụ chia sẻ tương tự của ODbL khi tạo dữ liệu phái sinh, hoặc điều khoản quota API bản đồ). | Rà soát pháp lý riêng từng nguồn dữ liệu (tách rõ lớp phái sinh, ghi nguồn đầy đủ) và ký thỏa thuận hạn mức chính thức trước khi bật dịch vụ trực tuyến cho khách hàng. |

---

## 4. Vì sao không dùng công cụ miễn phí

| Cách làm | Được gì | Thiếu gì khi chọn khu vực mở quán | Chi phí |
|---|---|---|---|
| Tự đi khảo sát | Thấy mặt tiền, dòng người, chỗ để xe: những thứ VietMarket Map không đo được | Khó so nhiều phường theo cùng một cách | Công đi lại, chưa có số đo |
| Google Maps (ứng dụng) | Tìm quán, xem đánh giá và ảnh | Không xếp hạng 126 xã/phường theo dân số, điểm hút khách và số đối thủ trong một bảng | Miễn phí |
| Google Maps Platform | API đếm địa điểm theo vùng | Phải tự lập trình, tự ghép dân số và địa giới | API đếm địa điểm: 5.000 lượt miễn phí mỗi tháng, sau đó 10 USD/1.000 lượt [1] |
| Phần mềm quản lý quán (ví dụ Sapo) | Bán hàng, kho, nhân viên sau khi đã mở quán | Không phải công cụ chọn khu vực | Từ 249.000 đ/tháng [2] |
| Thuê tư vấn | Có người chịu trách nhiệm phân tích | Chưa so sánh được | Chưa tìm thấy bảng giá công khai |
| **VietMarket Map Pro** | So sánh khu vực và mặt bằng trên cùng nguồn, ghi rõ độ tin cậy, xuất báo cáo | Không dự báo doanh thu, không thay khảo sát thực địa | 149.000 đ/30 ngày |

**Trả lời ngắn:** người sắp mở quán trả tiền để bớt số nơi phải đi xem. Google Maps cho biết *có gì ở một nơi*; VietMarket Map giúp chọn *nơi nào nên đi xem trước*. Sau đó vẫn phải đi thực địa. Việc này có giúp tiết kiệm thời gian thật hay không là giả định G1, chưa kiểm chứng.

Giá Sapo chỉ cho thấy mức phí phần mềm đang được chào cho quán nhỏ, không chứng minh khách sẽ trả 149.000 đ cho VietMarket Map.

---

## 5. Chi phí và điểm hòa vốn

Bảng giá đọc ngày 27/12/2026. **Hiện tại nhóm dùng các gói miễn phí nên chưa mất tiền máy chủ.** Bảng dưới là phương án khi bán thật.

| Khoản mỗi tháng | Cách tính | Số tiền |
|---|---|---:|
| Vercel Pro | Một người dùng, 20 USD, trong mức dùng kèm theo [3] | 20,00 USD |
| Neon Launch, tính toán | *Giả định* 0,25 CU chạy liên tục 730 giờ × 0,106 USD [4] | 19,35 USD |
| Neon Launch, lưu trữ | *Giả định* 1 GB × 0,35 USD [4] | 0,35 USD |
| **Cộng máy chủ** | *Giả định* 1 USD = 26.000 đ | **39,70 USD ≈ 1.032.070 đ** |
| WeMap, tên miền, thuế | Chưa có báo giá hoặc chưa tính | Chưa rõ |
| Phí thanh toán | 0,8% giao dịch nội địa qua VNPAY, theo biểu phí một ngân hàng đối tác [5] | 1.192 đ/đơn |

Mỗi đơn Pro còn lại 149.000 − 1.192 = **147.808 đ**. Số khách Pro cần có **trong cùng một tháng** để hòa vốn:

| Tình huống (công người là giả định) | Chi phí tháng | Khách Pro cần có | So với 7.601 điểm cà phê ở Hà Nội |
|---|---:|---:|---:|
| Chỉ máy chủ | 1.032.070 đ | **7** | 0,1% |
| Thêm 10 triệu đ công cập nhật dữ liệu | 11.032.070 đ | **75** | 1,0% |
| Thêm 30 triệu đ công kỹ thuật và dữ liệu | 31.032.070 đ | **210** | 2,8% |

7.601 là số bản ghi cà phê sau gộp, **chưa xác minh** và là quán đã mở, không phải số người sắp mở quán. Cột cuối chỉ để hình dung độ lớn, không phải thị phần. Phí WeMap khi dùng thương mại có thể làm số khách cần có tăng lên.

**Điểm yếu cần nói thẳng:** người mở một quán có thể chỉ mua một kỳ rồi thôi. Khi đó 75 khách mỗi tháng nghĩa là 900 lượt mua mới mỗi năm. Vì vậy hướng lâu dài là chuỗi và đơn vị tư vấn, những bên chọn mặt bằng nhiều lần.

### Quy mô thị trường: biết gì, chưa biết gì

- **Có nguồn:** cả nước có khoảng 299.900 cơ sở ăn uống giữa năm 2025, giảm 7,1% so với 323.010 cuối năm 2024; khoảng 50.000 cơ sở đóng cửa trong nửa đầu năm; Hà Nội giảm trên 11% [6].
- **Nhóm suy ra:** muốn khớp hai số trên thì phải có khoảng 27.000 cơ sở mở mới trong cùng kỳ. Nguồn đã đọc không nêu số này.
- **Chưa biết:** mỗi năm có bao nhiêu quán cà phê mở mới ở Hà Nội và bao nhiêu người chịu trả phí. Vì vậy nhóm không đưa ra doanh thu dự kiến.

Nhiều quán mở và đóng cho thấy chọn sai có cái giá thật, nhưng nguồn không nói bao nhiêu quán đóng cửa vì vị trí.

---

## 6. Khách hàng mục tiêu và hành trình mua

Hai chân dung là **giả định của nhóm**, không phải người thật hay kết quả phỏng vấn.

| | Người mở quán đầu tiên | Người phụ trách mở điểm của chuỗi nhỏ |
|---|---|---|
| Việc cần làm | Chọn 2–3 phường để đi xem mặt bằng | So nhiều mặt bằng, trình báo cáo cho quản lý |
| Lo ngại | Mở ở nơi đã quá nhiều quán | Số liệu không rõ nguồn, khó thuyết phục |
| Dùng nhiều | Tab Chọn, hồ sơ phường, gợi ý địa điểm | So sánh mặt bằng, đổi trọng số, PDF/Excel |
| Lý do trả tiền | Cần lưu nhiều phương án, hết 5 lượt trong ngày | Cần xuất báo cáo |
| Gói phù hợp | Miễn phí, rồi Pro một kỳ | Pro nhiều kỳ, sau này là Doanh nghiệp |

**Hành trình:** xem bản đồ không cần tài khoản → đăng ký để dùng gợi ý địa điểm → gặp giới hạn hoặc tính năng Pro → xem bảng giá → đọc điều khoản, xác nhận đơn → trả qua VNPay → dùng Pro ngay → hết 30 ngày thì tự chọn mua tiếp. Luồng này đã chạy trên trang thật với VNPay sandbox ngày 27/12/2026.

---

## 7. Phễu người dùng và chỉ số đo

Không cần thêm công cụ theo dõi bên ngoài: phần lớn chỉ số tính được từ database hiện có. **Chưa có người dùng thật nên chưa có kết quả và chưa đặt mục tiêu.**

| Bước | Chỉ số | Lấy từ đâu |
|---|---|---|
| Đăng ký | Tài khoản mới mỗi tuần | `users` |
| Dùng thử | Tài khoản dùng công cụ vị trí ít nhất một lần ÷ tài khoản mới | `feature_usage` |
| Thấy giá trị | Tài khoản có lưu dự án ÷ tài khoản mới | `projects` |
| Muốn mua | Tài khoản tạo đơn ÷ tài khoản đã dùng thử | `payments` |
| Trả tiền | Đơn thành công ÷ đơn đã tạo | `payments` |
| Mua lại | Khách có từ hai kỳ ÷ khách đã trả tiền | `subscriptions` |

Chưa đo được: lượt xem trang và số người bấm vào bảng giá mà không tạo đơn. Muốn đo thì phải thêm chức năng ghi nhận và cập nhật chính sách bảo mật.

---

## 8. Nguyên tắc tuân thủ và đạo đức dữ liệu

- **Không thu thập hay thương mại hóa dữ liệu cá nhân:** Không lưu số điện thoại cá nhân, CCCD hay lịch sử giao dịch từng khách hàng; chỉ tiếp nhận số liệu tổng hợp cấp xã/tháng do người dùng tự nhập để tính toán cục bộ.
- **Trung thực về giới hạn phân tích:** Mọi màn hình và báo cáo luôn hiển thị nguồn gốc, thời điểm chụp, trạng thái chưa xác minh và khuyến cáo kiểm chứng thực địa — không dùng điểm thử nghiệm để cam kết doanh số hay hiệu quả đầu tư.
- **Tuân thủ giấy phép nguồn mở:** Duy trì ghi công bắt buộc (`© OpenStreetMap contributors, ODbL`, Overture Maps và các nguồn thống kê thứ cấp) trên giao diện và tệp xuất báo cáo.

## Nguồn

1. [Bảng giá Google Maps Platform](https://developers.google.com/maps/billing-and-pricing/pricing), mục Places Aggregate API.
2. [Bảng giá Sapo FnB](https://www.sapo.vn/bang-gia-sapo-fnb.html), gói Start Up; 170.000 đ/tháng nếu mua từ 2 năm, phí khởi tạo tính riêng.
3. [Bảng giá Vercel](https://vercel.com/pricing).
4. [Bảng giá Neon](https://neon.com/pricing), cập nhật 23/12/2026.
5. [Biểu phí chấp nhận thanh toán qua VNPAY của Nam A Bank](https://www.namabank.com.vn/Data/Sites/1/media/bieu-phi/doanh-nghiep/2026/website_bi%E1%BB%81u-ph%C3%AD-d%E1%BB%8Bch-v%E1%BB%A5-%C3%A1p-d%E1%BB%A5ng-cho-%C4%91%C6%A1n-v%E1%BB%8B-ch%E1%BA%A5p-nh%E1%BA%ADn-thanh-to%C3%A1n---15.06.2026.pdf), hiệu lực 15/06/2026, mục 3.1. Phí khi ký trực tiếp với VNPAY có thể khác.
6. [Sài Gòn Giải Phóng, 15/10/2025](https://www.sggp.org.vn/hon-50000-cua-hang-an-uong-dong-cua-o-viet-nam-post818148.html), dẫn báo cáo của iPOS.vn.
