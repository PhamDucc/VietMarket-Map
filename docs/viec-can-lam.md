# Việc còn lại để hoàn thiện VietMarket Map

**Rà ngày 25/12/2026**, trên mã nguồn và hệ thống đang chạy. File này gom mọi việc còn thiếu vào một chỗ. Chi tiết kỹ thuật cũ vẫn ở [PLAN.md](../PLAN.md); trạng thái từng mục báo cáo ở [mapping-bao-cao.md](reports/mapping-bao-cao.md).

> File báo cáo gốc tuần 1–5 không có trên máy lúc rà. Nhóm cần đối chiếu lại danh sách này với báo cáo đó trước khi chia việc.

**Mức ưu tiên**

- **P0**: thiếu thì hở ngay trọng tâm môn học hoặc đề bài.
- **P1**: cần để sản phẩm chỉn chu và trả lời được câu hỏi khi bảo vệ.
- **P2**: làm khi P0 và P1 đã xong.

## 1. Đã có, không cần làm lại

| Yêu cầu của đề | Hiện trạng |
| --- | --- |
| Địa giới tỉnh, xã/phường | 34 tỉnh, 126 xã/phường Hà Nội |
| Đường phố, ngõ ngách | 208.148 đường, có bộ lọc ngõ |
| PoI | 14.729 điểm OSM, 9 nhóm |
| Dân số theo xã/phường | Đủ 126/126, số tham chiếu năm 2025 |
| Công ty | 19.007 hồ sơ, 7.892 hồ sơ hiện trên bản đồ (phần lớn là vị trí tham khảo) |
| WeMap SDK | Bản đồ nền, đổi kiểu nền, tìm địa chỉ, chỉ đường ô tô |
| Hỗ trợ quyết định | Xếp hạng, so sánh, gợi ý địa điểm, vùng phục vụ 5/10/15 phút |
| Xuất báo cáo | PDF và Excel trong Studio |

## 2. Quyết định cần chốt trước

Tài liệu và mã đang nói khác nhau ở các điểm sau. Chốt sớm để tránh bị hỏi mà mỗi người trả lời một kiểu.

- [ ] **Khảo sát:** `PLAN.md` đặt mục tiêu ít nhất 100 phiếu, nhưng [customer-survey.md](customer-survey.md) ghi "Không thu phiếu". *Đề xuất: có thu phiếu, vì đề bài hỏi về nhu cầu và mong muốn của khách hàng.*
- [ ] **Vùng phục vụ:** `PLAN.md` ghi "Không làm isochrone", nhưng tính năng này đã có. *Đề xuất: giữ tính năng, sửa `PLAN.md` và báo cáo.*
- [ ] **Đơn vị chấm điểm:** báo cáo cam kết lưới 250 m và percentile rank; tab Xếp hạng đang chấm theo xã/phường, chuẩn hóa min-max. *Đề xuất: xã/phường cho toàn Hà Nội, lưới 250 m cho riêng phường Cầu Giấy.*
- [ ] **Quy tắc JavaScript:** tài liệu ghi chỉ có `map.js`, thực tế có 5 tệp. *Đề xuất: sửa tài liệu theo mã.*
- [ ] **Thư viện PDF:** kế hoạch ghi WeasyPrint, mã dùng ReportLab. *Đề xuất: giữ ReportLab, sửa tài liệu.*
- [ ] **Chỉ đường:** WeMap hiện chỉ trả tuyến ô tô; đi bộ và xe máy dùng mạng OSM. *Đề xuất: gửi câu hỏi cho WeMap, trong lúc chờ thì ghi rõ giới hạn.*
- [ ] Chốt ngày bảo vệ, ngày đóng băng tính năng.

## 3. P0: Thương mại điện tử

Hiện **chưa có** tài khoản, gói dịch vụ hay thanh toán. Đây là khoảng trống lớn nhất so với tên môn học.

### 3.1 Tài khoản

- [ ] Migration mới cho `users`, `subscriptions`, `projects`, `payments`.
- [ ] Đăng ký, đăng nhập, đăng xuất; mật khẩu băm bằng argon2 hoặc bcrypt.
- [ ] Phiên lưu trong cookie `HttpOnly`, `Secure`, `SameSite`; biểu mẫu có chống CSRF.
- [ ] Giới hạn số lần đăng nhập sai; thông báo lỗi không tiết lộ email đã tồn tại hay chưa.
- [ ] Trang tài khoản: gói hiện tại, ngày hết hạn, lịch sử thanh toán.

**Xong khi:** đăng ký → đăng nhập → đăng xuất chạy trọn trên trình duyệt và có test tự động.

### 3.2 Gói dịch vụ và phân quyền

Khung đề xuất để nhóm bàn, chưa kiểm chứng với khách hàng:

| Tính năng | Miễn phí | Pro | Doanh nghiệp |
| --- | --- | --- | --- |
| Bản đồ, tìm kiếm, hồ sơ xã/phường | Có | Có | Có |
| Gợi ý địa điểm, vùng phục vụ | Giới hạn lượt | Có | Có |
| Lưu dự án | Giới hạn số lượng | Có | Có |
| Chỉnh trọng số, so sánh, xuất PDF/Excel | Không | Có | Có |
| Nhiều người dùng chung, truy cập API | Không | Không | Có (có thể chỉ mô tả) |

- [ ] Chốt bảng quyền và giá; ghi rõ giá là đề xuất.
- [ ] Trang bảng giá, so sánh ba gói.
- [ ] Kiểm tra quyền ở **backend**, trả 403 khi thiếu quyền; không chỉ ẩn nút trên giao diện. Phải khóa cả đường proxy `/api/v1/*` của frontend.
- [ ] Khi bị chặn, hiện lời mời nâng cấp nêu rõ tính năng mở khóa.
- [ ] Test: tài khoản miễn phí nhận 403, tài khoản Pro nhận 200.

### 3.3 Thanh toán VNPay sandbox

Kế hoạch ghi là tùy chọn, nhưng nên làm vì nó tạo thành luồng mua hàng trọn vẹn để demo.

- [ ] Nhóm tự đăng ký tài khoản sandbox; khóa bí mật chỉ nằm trong `.env`.
- [ ] Trạng thái đơn: chờ thanh toán, thành công, thất bại, hết hạn.
- [ ] Tạo URL thanh toán có chữ ký; giá lấy từ máy chủ, không nhận từ trình duyệt.
- [ ] Xử lý IPN: kiểm tra chữ ký, số tiền, mã đơn; gọi lặp lại không cộng gói hai lần.
- [ ] Chỉ nâng gói theo IPN đã xác thực, không theo trang quay về.
- [ ] Trang kết quả và hóa đơn đơn giản; ghi rõ "môi trường thử nghiệm".
- [ ] Test: sai chữ ký, sai số tiền, IPN lặp, người dùng hủy.

### 3.4 Lưu và mở lại dự án

Studio hiện chỉ lưu phương án trong trình duyệt, đổi máy là mất.

- [ ] Lưu tên, điểm A/B, ngành, phường, trọng số, danh sách so sánh.
- [ ] Trang danh sách dự án: mở lại, đổi tên, xóa có xác nhận.
- [ ] Người dùng không xem được dự án của người khác (có test).
- [ ] Chuyển phương án đang lưu trong trình duyệt vào tài khoản.

### 3.5 Mô hình kinh doanh

- [ ] Viết `docs/business-model.md`: khách hàng mục tiêu, vấn đề, giá trị, kênh, nguồn thu, cấu trúc chi phí.
- [ ] Business Model Canvas một trang.
- [ ] So sánh với cách làm thay thế: tự khảo sát, thuê tư vấn, Google Maps, các công cụ bản đồ khác. Ghi nguồn cho mọi nhận định.
- [ ] Chi phí vận hành: máy chủ, lượt gọi WeMap, cập nhật dữ liệu.
- [ ] Ước lượng thị trường và điểm hòa vốn; tách số có nguồn với giả định.
- [ ] Phễu người dùng và chỉ số đo: đăng ký, dùng thử, nâng cấp, gia hạn.

## 4. P0: Nhu cầu và mong muốn của khách hàng

Đề bài có tên "Customer needs and wants" nhưng hệ thống đang có **0 phiếu**. Bảng hỏi 11 câu, bảng mã và mô-đun tổng hợp đã sẵn.

- [ ] Tạo biểu mẫu từ bảng hỏi; câu đầu là đồng ý tham gia; không hỏi tên, số điện thoại, email.
- [ ] Thử với vài người, sửa câu khó hiểu.
- [ ] Thu ít nhất 100 phiếu hợp lệ, ở ít nhất hai cụm tại Cầu Giấy. Ghi ngày, địa điểm, cách chọn mẫu.
- [ ] Làm sạch, nạp dữ liệu; ghi số phiếu bị loại và lý do.
- [ ] Hiện kết quả trên giao diện: tần suất mua, khung giờ, giá thường trả và giá tối đa, điều chưa hài lòng, mong muốn; luôn kèm cỡ mẫu.
- [ ] Tách rõ **nhu cầu** và **mong muốn** khi trình bày, đúng cách đề bài gọi.
- [ ] Rút ra 2–3 phát hiện và nêu chúng thay đổi gợi ý địa điểm thế nào.
- [ ] Ghi giới hạn: mẫu thuận tiện, không đại diện cho toàn Hà Nội.

**Không tự tạo phiếu.** Nếu không đủ 100 thì báo đúng số thu được.

## 5. P0: Triển khai trực tuyến

- [ ] Chọn máy chủ đủ chạy PostGIS và bộ dữ liệu; đo dung lượng và RAM thực dùng trước khi chọn.
- [ ] Cấu hình Compose riêng cho production: bỏ `--reload`, bỏ gắn mã nguồn, tự khởi động lại, có kiểm tra sức khỏe cho cả ba dịch vụ.
- [ ] Chỉ mở frontend ra Internet; đóng cổng database và backend.
- [ ] Đổi mật khẩu database mặc định `vmm`; bí mật nằm ngoài Git.
- [ ] Tên miền và HTTPS.
- [ ] Token WeMap giới hạn theo tên miền, vì token nằm trong trình duyệt và ai cũng xem được.
- [ ] Giới hạn tần suất cho đăng nhập và các API tính toán nặng.
- [ ] Sao lưu database, thử khôi phục một lần.
- [ ] Rà dữ liệu danh bạ công ty trước khi công khai: quyền sử dụng nguồn và thông tin cá nhân. Chưa chắc thì tắt lớp này trên bản công khai.
- [ ] Mở link trên máy khác và điện thoại, đi hết kịch bản demo.

## 6. P1: Giao diện

- [ ] **Giảm rối khi mở trang:** đã làm chấm nhỏ dần theo mức phóng, mốc tham khảo vẽ nhạt, mặc định chỉ bật lớp quán cà phê; còn thiếu gom cụm PoI và công ty, bấm cụm để phóng to.
- [x] **Thống nhất hai trang:** dùng chung token màu, font, thành phần (`app.css`) và thanh điều hướng (`partials/topbar.html`).
- [ ] **Đưa WeMap vào Studio:** trang này không có bản đồ WeMap. Tab Mặt bằng nên chọn điểm trên bản đồ WeMap.
- [ ] Đường dẫn qua lại: chọn khu vực trong Studio thì mở đúng khu vực đó trên bản đồ.
- [ ] Trang giới thiệu: sản phẩm cho ai, làm được gì, nút dùng thử, bảng giá.
- [ ] Hướng dẫn nhanh lần đầu theo luồng: chọn ngành → xem khu vực → so sánh → xác minh.
- [x] Tab Hồ sơ lúc chưa chọn phường: có hướng dẫn và nút mở phường thí điểm Cầu Giấy.
- [x] Sửa nhãn dân số còn hiện chữ thô "reference" thành "Tham chiếu".
- [ ] Vẽ vòng 400/800 m quanh điểm A (API `locations/analyze` đã có).
- [ ] Hiện khoảng trống thị trường trên bản đồ (API `market/gaps` đã có).
- [ ] Liệt kê 3 điểm hút khách gần nhất, bấm để chỉ đường.
- [ ] Nút quay về cấp hành chính cao hơn.
- [ ] Chú giải ghi năm của số liệu.
- [ ] Bản đồ toàn quốc: mới có dân số của 1/34 tỉnh. Nạp dân số 33 tỉnh còn lại từ nguồn chính thức, hoặc ẩn chỉ số này ở cấp tỉnh.
- [ ] Kiểm tra trên điện thoại và máy tính bảng.
- [ ] Khả năng tiếp cận: dùng bàn phím, độ tương phản, nhãn biểu mẫu.
- [ ] Trang 404 và 500 bằng tiếng Việt; trạng thái đang tải và lỗi nhất quán.
- [ ] Đưa ảnh bản đồ vào báo cáo PDF (hiện chỉ có bảng).

## 7. P1: Mô hình và dữ liệu

### 7.1 Làm cho điểm số thuyết phục

Với trọng số mặc định, 126 xã/phường nhận: 66 "Không đề xuất", 55 "Thiếu dữ liệu", 5 "Đối chiếu nguồn thứ cấp". Người dùng không nhận được đề xuất rõ ràng nào.

- [ ] Xem lại ngưỡng và cách gọi tên nhãn. Không hạ ngưỡng chỉ để có kết quả đẹp; ghi lý do chọn ngưỡng.
- [ ] Tách "điểm thấp" với "chưa đủ dữ liệu để kết luận".
- [ ] Đưa kết quả khảo sát vào chỉ tiêu nhu cầu, hiện đang bị loại vì chưa có dữ liệu.
- [ ] Hiện lưới 250 m của Cầu Giấy lên bản đồ: tệp 82 ô đã có, nhưng chưa có dân số và điểm số theo ô.
- [ ] Phân tích độ nhạy: đổi mỗi trọng số ±10 điểm phần trăm, đếm số khu trong top 10 giữ hạng.
- [ ] Giải thích thống nhất ba loại điểm đang có: Xếp hạng, gợi ý địa điểm và chỉ số nhu cầu của Studio. Giao diện đã đặt tên riêng và ghi chú không so được với nhau; còn thiếu phần giải thích trong báo cáo.

### 7.2 Kiểm chứng

- [ ] Thêm cửa hàng chuỗi. Mẫu hiện có 10 điểm; 9 điểm nằm trong ô có trường, chợ hoặc trạm, nhưng các ô đó đã chiếm khoảng 70% diện tích phường. Kết quả này **chưa** chứng minh mô hình đúng.
- [ ] Bỏ cửa hàng chuỗi khỏi dữ liệu đầu vào, tính lại điểm, đo tỷ lệ rơi vào top 20% ô rồi so với mức ngẫu nhiên 20%.
- [ ] Báo cáo kết quả kể cả khi không tốt, kèm cách hiểu.

### 7.3 Xác minh thực địa

- [ ] Phường Cầu Giấy đang có 0/356 điểm được xác minh. Kiểm tra trước 30–50 quán: còn mở không, đúng vị trí không, tầm giá.
- [ ] Chụp ảnh mặt tiền, ghi ngày; tránh chụp rõ mặt người.
- [ ] Tính tỷ lệ OSM đúng, sai, thiếu và ghi vào báo cáo.
- [ ] Duyệt thêm địa chỉ công ty: hiện mới 2 địa chỉ được duyệt.

### 7.4 Nguồn và giấy phép

- [ ] Rà `docs/data-sources.md`: nguồn, ngày lấy, giấy phép, giới hạn của từng lớp.
- [ ] 17.312/19.007 hồ sơ công ty thiếu ngành: bổ sung được bao nhiêu thì ghi rõ, còn lại hiện "chưa rõ".
- [ ] Ghi công WeMap và OpenStreetMap ở mọi bản đồ, PDF, Excel.

## 8. P1: Chất lượng kỹ thuật

- [ ] Xác nhận CI chạy xanh trên GitHub; lúc rà chưa kiểm tra được.
- [ ] Sửa đường dẫn huy hiệu CI ở đầu README: đang ghi `VieMarket-Map`, thiếu chữ "t".
- [ ] Bảo vệ nhánh `main`: cần CI xanh và một người duyệt.
- [ ] Giảm thời gian tải địa giới: phản hồi 3 MB, khoảng 1,2 giây, chưa nén. Bật gzip, đơn giản hóa ranh giới theo mức thu phóng, thêm bộ nhớ đệm.
- [ ] Đo và ghi thời gian phản hồi của hồ sơ, tìm kiếm, phân tích vị trí.
- [ ] Tiêu đề bảo mật cho frontend: CSP, chống nhúng khung, chống đoán kiểu nội dung.
- [ ] Test trình duyệt cho bản đồ WeMap với style giả: Marker, đổi nền không mất lớp, vẽ vùng.
- [ ] Test trên máy đọc phải token thật trong `.env` khi biến môi trường để trống, làm sai vài test. Sửa để test luôn tách khỏi `.env`.
- [ ] `mypy` trong Docker trên Windows báo "Bus error". Đặt thư mục cache trong container.
- [ ] Chạy thử README trên một máy sạch; mỗi thành viên tự chạy được một lần.
- [ ] Thêm giấy phép mã nguồn (`LICENSE`), tách với giấy phép dữ liệu.
- [ ] Viết trang giới thiệu hệ thống. Bản `gioi-thieu-he-thong.md` trước đây không còn trong repo.

## 9. P0: Hồ sơ nộp và bảo vệ

### 9.1 Báo cáo

- [ ] Điền mọi ô `[ ]` bằng số đo thật; chưa có thì ghi "chưa đo".
- [ ] Ảnh chụp cho từng tính năng, che token.
- [ ] Bảng nghiệm thu 11 tiêu chí: Đạt, Đạt một phần, Chưa; nêu lý do.
- [ ] Tài liệu tham khảo [1]–[11] đủ đường dẫn.
- [ ] Đối chiếu số tỉnh, số xã toàn quốc với nguồn chính thức.
- [ ] Rà lại toàn bộ `mapping-bao-cao.md`: nhiều dòng vẫn theo lần rà 13/12, đã cũ so với mã.
- [ ] Đánh dấu lại `PLAN.md`: còn 130 mục mở, một số đã làm mà chưa tích.
- [ ] Mục hạn chế và hướng phát triển viết thẳng thắn.

### 9.2 Tài liệu và trình bày

- [ ] `docs/user-guide.md` có ảnh từng bước.
- [ ] Slide: vấn đề → khách hàng → demo → WeMap → mô hình điểm và kiểm chứng → mô hình kinh doanh → hạn chế.
- [ ] Video 3–5 phút, dùng làm phương án dự phòng khi mất mạng.
- [ ] Mỗi người trình bày được phần mình làm và hiểu tổng thể.

### 9.3 Đóng góp của từng người

Một tài khoản đang có 134/145 commit.

- [ ] Ghi bảng đóng góp thật, gồm cả việc ngoài mã: khảo sát, thực địa, báo cáo, thiết kế.
- [ ] Từ nay mỗi người commit phần mình làm bằng tài khoản của mình, qua PR.
- [ ] Không sửa lịch sử Git để làm đẹp số liệu.

## 10. Kịch bản demo đề xuất

Kể theo một nhân vật: *một bạn trẻ muốn mở quán cà phê mang đi ở Cầu Giấy*.

1. Vào trang giới thiệu, đăng ký tài khoản miễn phí.
2. Xem bản đồ Hà Nội, tìm "cau giay" không dấu, mở hồ sơ phường.
3. Xem khách hàng ở đây cần gì và muốn gì theo khảo sát.
4. Bấm tính năng Pro, được mời nâng cấp, thanh toán bằng VNPay sandbox.
5. Nhận gợi ý địa điểm, mở "Vì sao?".
6. Chọn một điểm, xem vùng phục vụ 5/10/15 phút.
7. Chỉ đường bằng WeMap.
8. So sánh hai vị trí, đổi trọng số để thấy hạng thay đổi.
9. Lưu dự án, xuất PDF, đăng xuất rồi đăng nhập để mở lại.
10. Nói rõ hạn chế và việc cần khảo sát tiếp.

Các bước 1, 3, 4 và phần lưu dự án ở bước 9 phụ thuộc các mục P0 chưa làm.

## 11. Câu hỏi nên chuẩn bị

| Câu hỏi | Cần có để trả lời |
| --- | --- |
| Hệ thống này là thương mại điện tử ở chỗ nào? | Luồng gói dịch vụ, thanh toán (mục 3) |
| Ai trả tiền, vì sao không dùng Google Maps? | Mô hình kinh doanh (3.5) |
| Làm sao biết điểm số đúng? | Kiểm chứng và độ nhạy (7.1, 7.2) |
| Khách hàng thật cần gì? | Kết quả khảo sát (mục 4) |
| Dữ liệu lấy ở đâu, có được phép dùng không? | Bảng nguồn và giấy phép (7.4) |
| WeMap dùng vào những việc gì? | Bản đồ nền, tìm địa chỉ, chỉ đường ô tô; nêu rõ phần nào dùng OSM |
| Vì sao chỉ có Hà Nội? | Phạm vi đề bài là một tỉnh; quy trình nạp dữ liệu để mở rộng |
| Người dùng tự gọi API để bỏ qua trả phí được không? | Kiểm tra quyền ở backend (3.2) |

## 12. P2: Nếu còn thời gian

- [ ] Quên mật khẩu và xác minh email.
- [ ] Mã giảm giá hoặc dùng thử Pro có thời hạn.
- [ ] Trang quản trị: người dùng, đơn hàng, doanh thu thử nghiệm.
- [ ] Chia sẻ dự án bằng đường dẫn chỉ xem.
- [ ] Lớp giá thuê mặt bằng, nếu tìm được nguồn hợp lệ.
- [ ] Thêm ngành hàng có phân tích riêng, không chỉ đổi bộ lọc.
- [ ] Tìm theo tiêu chí, ví dụ "ít hơn 5 quán, gần trường học".

## 13. Thứ tự làm

1. **Song song ngay:** chốt quyết định (mục 2), thu khảo sát, đi thực địa, viết mô hình kinh doanh, liên hệ WeMap, đăng ký VNPay sandbox. Các việc này phụ thuộc người khác hoặc cần thời gian chờ.
2. **Mã:** tài khoản → phân quyền → thanh toán → lưu dự án.
3. **Triển khai sớm một bản thử,** không đợi đến cuối.
4. **Giao diện, kiểm chứng, nạp kết quả khảo sát.**
5. **Đóng băng tính năng,** rồi mới chụp ảnh, quay video, làm slide.
6. **Tập demo** trên link trực tuyến, có video dự phòng.

**Nếu thiếu thời gian,** cắt theo thứ tự: mục 12, rồi các việc nhỏ ở mục 6, rồi lưới 250 m. Giữ lại tài khoản, thanh toán, khảo sát, triển khai và hồ sơ nộp.

## 14. Kiểm tra lần cuối trước khi nộp

- [ ] Link trực tuyến mở được trên máy lạ và điện thoại.
- [ ] Luồng đăng ký → thanh toán → dùng Pro → lưu → xuất PDF chạy trọn.
- [ ] Không còn dữ liệu demo hoặc số liệu không có nguồn.
- [ ] Không có token, mật khẩu, dữ liệu danh bạ nội bộ trong Git, ảnh, slide, video.
- [ ] CI xanh, README đúng, bảng nghiệm thu đủ.
- [ ] Số liệu trong slide, báo cáo và hệ thống khớp nhau.
