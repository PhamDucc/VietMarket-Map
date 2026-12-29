# Việc còn lại để hoàn thiện VietMarket Map

**Rà ngày 28/12/2026.** File này gom mọi việc còn thiếu vào một chỗ. Kế hoạch gốc ở [PLAN.md](../PLAN.md); trạng thái từng mục báo cáo ở [mapping-bao-cao.md](reports/mapping-bao-cao.md).

Trang thật đang chạy: <https://vietmarketmap.vercel.app>. Phần mã gần như đã xong; việc còn lại chủ yếu là hồ sơ nộp, trình bày và vài quyết định của nhóm.

**Mức ưu tiên**

- **P0**: thiếu thì hở ngay trọng tâm môn học hoặc đề bài.
- **P1**: cần để sản phẩm chỉn chu và trả lời được câu hỏi khi bảo vệ.
- **P2**: làm khi P0 và P1 đã xong.

**Làm trước**

| Thứ tự | Việc | Xong khi |
| --- | --- | --- |
| 1 | Quyết định về danh bạ công ty (mục 2) | Có câu trả lời, trang thật khớp với quyết định |
| 2 | Duyệt ba trang chính sách (3.6) | Nhóm đã đọc và đồng ý |
| 3 | Giới hạn token WeMap theo tên miền (5.4) | Token không dùng được ở trang khác |
| 4 | Báo cáo, ảnh chụp, slide (mục 9) | Số liệu khớp với hệ thống |
| 5 | Tập demo, quay video dự phòng (mục 10) | Đi trọn kịch bản một lần, có bấm giờ |

## 1. Đã có, không cần làm lại

| Yêu cầu của đề | Hiện trạng |
| --- | --- |
| Địa giới tỉnh, xã/phường | 34 tỉnh, 126 xã/phường Hà Nội |
| Đường phố, ngõ ngách | 208.148 đường, có bộ lọc ngõ |
| PoI | 14.729 điểm OSM, 9 nhóm |
| Dân số theo xã/phường | Đủ 126/126, số tham chiếu năm 2025 |
| Công ty | 19.468 hồ sơ trong danh bạ; 10.329 hồ sơ có mốc trên bản đồ, trong đó chỉ 51 hồ sơ đã duyệt |
| WeMap SDK | Bản đồ nền, đổi kiểu nền, tìm địa chỉ, chỉ đường ô tô; thêm chế độ SDK chạy với nền nội bộ khi không có mạng |
| Hỗ trợ quyết định | Xếp hạng kèm độ ổn định, so sánh, gợi ý địa điểm, vùng phục vụ 5/10/15 phút, lưới 250 m Cầu Giấy |
| Xuất báo cáo | PDF và Excel trong Studio; PDF kèm bản đồ lưới Cầu Giấy; PDF của từng dự án đã lưu, có nền WeMap |
| Thị trường mở rộng | 115.448 bản ghi trong gói của nhóm, 103.672 trên trang thật (không có giá thuê, giá bán); có cụm, bản đồ nhiệt, tra cứu; chưa xác minh |
| Triển khai trực tuyến | Hai dự án Vercel, PostGIS trên Neon, tệp dữ liệu trên Vercel Blob |
| Tài khoản và gói dịch vụ | Đăng ký, đăng nhập, bảng giá, phân quyền Miễn phí/Pro ở backend, mua gói qua VNPay sandbox |
| Dự án đã lưu | Lưu, mở lại, đổi tên, xóa; dùng được trên máy khác sau khi đăng nhập |
| Chính sách | Điều khoản, bảo mật, thanh toán và hoàn tiền; mở từ chân trang, đăng ký, thanh toán. Đối chiếu luật: [legal.md](legal.md) |
| Nhu cầu và mong muốn | Ba nhóm khách, mức giá, nguồn và giới hạn trong Studio, tab Nhu cầu và giá |
| Mô hình kinh doanh | Canvas và 5 giả định cần kiểm chứng: [business-model.md](business-model.md) |
| Bản nộp ngoại tuyến | [submission.md](submission.md), chạy bằng `compose.submit.yml` |

## 2. Quyết định cần chốt

- [ ] **Danh bạ công ty:** có đưa lên trang thật không. Hiện chỉ có trên máy. Cần rà quyền dùng nguồn và thông tin cá nhân.
- [ ] **Bản nộp ngoại tuyến** đang mở toàn bộ tính năng (`PLANS_ENFORCED=false`), nên người chấm sẽ không thấy phần phân quyền. Giữ hay bật giới hạn gói.
- [ ] Ngày bảo vệ và ngày đóng băng tính năng.
- [ ] Sửa báo cáo tuần 1–5 theo danh sách ở cuối [mapping-bao-cao.md](reports/mapping-bao-cao.md#chỗ-báo-cáo-cần-sửa-cho-khớp-với-mã-đã-làm).

**Đã chốt, để cả nhóm trả lời giống nhau**

- Khảo sát: không phát phiếu, không đi thực địa; dùng nguồn thứ cấp và đối chiếu trực tuyến.
- Công thức xã/phường: `0,40Q + 0,33A + 0,27(1 − C)`, chuẩn hóa min-max. Lưới 250 m: 60% hút khách, 40% ít cạnh tranh.
- Demo dùng WeMap trên trang thật; nền nội bộ làm dự phòng.
- Chỉ đường: ô tô dùng WeMap; đi bộ, xe máy và vùng phục vụ dùng mạng đường OSM, có ghi nguồn.
- Giá đồ uống: mốc chính là iPOS 2024 (52,3%); số nửa đầu 2026 chỉ là bối cảnh.
- Giá gói Pro: 149.000đ/tháng.
- Giá và lượt bán trên beFood: giữ trên trang, có ghi nguồn và ngày; không dùng để tính điểm.

## 3. P0: Thương mại điện tử

Đã có tài khoản và phân quyền theo gói. Đã mua được gói Pro qua VNPay sandbox trên máy và lưu được dự án vào tài khoản.

### 3.1 Tài khoản

- [x] Migration `0013`: `users`, `user_sessions`, `subscriptions`, `feature_usage`, `auth_attempts`. Bảng `payments` ở migration `0014`; `projects` ở `0015`; phiên bản chính sách đã đồng ý ở `0016`.
- [x] Đăng ký, đăng nhập, đăng xuất; mật khẩu băm bằng argon2.
- [x] Cookie phiên `HttpOnly`, `SameSite=Lax`, thêm `Secure` khi chạy HTTPS; từ chối yêu cầu ghi gửi từ trang khác (chống CSRF).
- [x] Giới hạn 5 lần thử mỗi email trong 15 phút; lỗi đăng nhập không cho biết email có tài khoản hay không.
- [x] Trang tài khoản: gói, ngày hết hạn, lượt dùng hôm nay, lịch sử gói.
- [ ] Trang đăng ký vẫn báo khác khi email đã có tài khoản. Muốn giấu hẳn thì cần xác minh email (mục 12).
- [x] Đổi mật khẩu (đăng xuất các thiết bị khác) và xóa hẳn tài khoản kèm mọi dữ liệu, ở trang Tài khoản.

### 3.2 Gói dịch vụ và phân quyền

| Tính năng | Miễn phí | Pro | Doanh nghiệp |
| --- | --- | --- | --- |
| Bản đồ, tìm kiếm, hồ sơ, xếp hạng mặc định | Có, không cần đăng nhập | Có | Có |
| Gợi ý địa điểm, vùng phục vụ | 5 lượt mỗi ngày, tính chung | Không giới hạn | Không giới hạn |
| Đổi trọng số, so sánh mặt bằng, xuất PDF/Excel/CSV | Không | Có | Có |
| Lưu và mở lại dự án | 1 dự án | Không giới hạn | Không giới hạn |

- [x] Kiểm tra quyền ở **backend**: 401 khi chưa đăng nhập, 403 khi thiếu quyền hoặc hết lượt; gọi thẳng API cũng bị chặn.
- [x] Trang bảng giá `/pricing` so sánh ba gói.
- [x] Khi bị chặn, hiện lời mời đăng nhập hoặc xem gói Pro.
- [x] Test: khách nhận 401, miễn phí nhận 403, Pro dùng được.
- [x] Nhóm chốt giá Pro 149.000đ/tháng (27/12/2026).
- [ ] Gói Doanh nghiệp mới khác Pro ở phần mô tả "hỗ trợ riêng": thêm quyền lợi thật hoặc nói rõ là gói tương lai.

Trên máy chưa có khóa VNPay, cấp Pro để demo bằng lệnh: `docker compose exec backend python -m pipelines.grant_plan <email> --days 30`.

Bản nộp ngoại tuyến có bật giới hạn gói hay không: xem mục 2.

### 3.3 Thanh toán VNPay sandbox

Đã trả thử thành công một đơn 149.000đ bằng thẻ thử trên VNPay sandbox ngày 27/12/2026. Trên trang thật cùng ngày: hủy đơn thì gói không đổi, trả bằng thẻ thử NCB thì lên Pro. VNPay đã gọi IPN về trang thật lúc 22:56:04, đúng lúc đơn được xác nhận, và không gọi lại.

- [x] Đăng ký tài khoản sandbox theo [tài liệu VNPay](https://sandbox.vnpayment.vn/apis/docs/thanh-toan-pay/pay.html), điền `VNPAY_TMN_CODE` và `VNPAY_HASH_SECRET` vào `.env`, rồi chạy `docker compose up -d`. Khóa bí mật chỉ nằm trong `.env`.
- [x] Thanh toán thử thành công một lần.
- [x] Thử hủy một đơn trên trang thật (27/12/2026).
- [x] IPN URL `https://vietmarketmap.vercel.app/payment/ipn` đã nhận được kết quả từ VNPay (27/12/2026).
- [x] Trạng thái đơn: chờ thanh toán, thành công, thất bại, hết hạn.
- [x] Tạo URL thanh toán có chữ ký; giá lấy từ máy chủ, không nhận từ trình duyệt.
- [x] Xử lý IPN: kiểm tra chữ ký, số tiền, mã đơn; gọi lặp hoặc gọi song song không cộng gói hai lần.
- [x] Chỉ nâng gói theo dữ liệu có chữ ký của VNPay. VNPay không gọi được IPN vào `localhost`, nên khi người dùng quay về, máy chủ hỏi VNPay bằng API tra cứu. Tra cứu không trả lời được thì dùng kết quả có chữ ký trên địa chỉ quay về.
- [ ] API tra cứu của sandbox trả "99 Unexpected error" cho mọi yêu cầu (thử ngày 27/12/2026): thử lại sau hoặc hỏi VNPay.
- [x] Trang kết quả kiêm biên nhận, ghi rõ "môi trường thử nghiệm"; danh sách đơn ở trang tài khoản.
- [x] Test: sai chữ ký, sai số tiền, IPN lặp, người dùng hủy, xem đơn của người khác; e2e mua gói trên trình duyệt với trang VNPay giả.

**Xong khi:** một tài khoản miễn phí thanh toán thử trên VNPay sandbox thật, lên Pro và dùng được ngay tính năng vừa bị chặn.

### 3.4 Lưu và mở lại dự án

- [x] Lưu tên, điểm A/B, ngành, phường, trọng số, danh sách so sánh từ trang bản đồ. Chỉ lưu lựa chọn, không lưu kết quả: mở lại thì tính trên dữ liệu hiện tại.
- [x] Lưu cả phương án so sánh mặt bằng và ô lưới Cầu Giấy trong trang Phân tích.
- [x] Trang danh sách `/projects`: mở lại, đổi tên, xóa có xác nhận.
- [x] Người dùng không xem, sửa, xóa được dự án của người khác (có test).
- [x] Chuyển phương án đang lưu trong trình duyệt vào tài khoản; cái nào chưa chuyển được vẫn ở lại trên máy.
- [x] Khách đặt điểm rồi mới đăng nhập thì không mất lựa chọn.
- [x] Gói Miễn phí lưu 1 dự án, Pro không giới hạn. Hết hạn Pro vẫn mở, sửa, xóa được dự án cũ.
- [ ] Vùng khảo sát tự vẽ chưa được lưu cùng dự án.

**Xong khi:** lưu trên máy này, đăng nhập ở máy khác mở lại đúng trạng thái. *(Đạt, có test trên hai trình duyệt riêng.)*

### 3.5 Mô hình kinh doanh

- [x] [business-model.md](business-model.md): khách hàng mục tiêu, giá trị, kênh, nguồn thu, cơ cấu chi phí, giả định cần kiểm chứng.
- [x] Business Model Canvas đủ 9 khối.
- [x] Canvas ghi cùng giá với trang bảng giá.
- [x] So sánh với cách làm thay thế: tự khảo sát, thuê tư vấn, Google Maps, các công cụ bản đồ khác. Ghi nguồn cho mọi nhận định.
- [x] Chi phí vận hành bằng số: máy chủ, phí thanh toán; công người là giả định.
- [ ] Hỏi WeMap giá dùng thương mại rồi bổ sung vào phần hòa vốn.
- [x] Ước lượng thị trường và điểm hòa vốn; tách số có nguồn với giả định.
- [x] Phễu người dùng và chỉ số đo: đăng ký, dùng thử, nâng cấp, gia hạn.
- [x] Chân dung 1–2 khách hàng mục tiêu và hành trình mua gói, dựa trên nguồn thứ cấp ở mục 4; phần giả định phải ghi là giả định.

**Xong khi:** trả lời được "ai trả tiền, trả cho cái gì, vì sao không dùng công cụ miễn phí".

### 3.6 Pháp lý và chính sách

- [x] Điều khoản sử dụng: phạm vi dịch vụ, số liệu chỉ để tham khảo, không bảo đảm kết quả kinh doanh.
- [x] Chính sách bảo mật: thu dữ liệu gì, để làm gì, lưu bao lâu, cách yêu cầu xóa.
- [x] Chính sách thanh toán, hủy gói, hoàn tiền; ghi rõ đang dùng môi trường thử nghiệm.
- [x] Chân trang có thông tin nhóm, kênh liên hệ và đường dẫn tới ba trang trên.
- [x] Ô đồng ý điều khoản khi đăng ký, không chọn sẵn; lưu thời điểm đồng ý.
- [x] Tra văn bản đang có hiệu lực về thương mại điện tử và bảo vệ dữ liệu cá nhân; ghi vào báo cáo số hiệu, điều khoản nào áp dụng và hệ thống đã đáp ứng tới đâu: [legal.md](legal.md).
- [x] Trang xem lại đơn `/checkout`: giá, thời hạn, ô đồng ý, trước khi sang VNPay.
- [ ] **Nhóm đọc và duyệt lại nội dung ba trang.** Đổi nội dung thì đổi `POLICY_VERSION` trong `frontend/app/ui.py`.
- [ ] Đặt `CONTACT_EMAIL` bằng email chung của nhóm và cử người trực: chính sách hứa phản hồi trong 2 ngày làm việc. Hiện chỉ có trang góp ý GitHub, ai cũng đọc được.
- [x] Ghi nơi đặt máy chủ (Singapore) và bên lưu dữ liệu (Vercel, Neon) vào `/privacy`.
- [ ] Đối chiếu số điều trong [legal.md](legal.md) với Công báo, rồi chép bảng vào báo cáo.

**Xong khi:** mở được cả ba trang từ chân trang và từ bước đăng ký, thanh toán. *(Đạt, có test trên trình duyệt.)*

## 4. P0: Nhu cầu và mong muốn của khách hàng

**Phần chính đã xong**, dùng nguồn thứ cấp, không phát phiếu. Xem [customer-study.md](customer-study.md), [coffee-study.md](coffee-study.md) và Studio, tab Nhu cầu và giá.

- [x] Tổng hợp nguồn đã công bố: iPOS và Nestlé, hai nghiên cứu của Q&Me; có đường dẫn và giới hạn.
- [x] Bảng tách **nhu cầu** và **mong muốn** cho ba nhóm: văn phòng, người học, người đi lại; ghi rõ là giả định.
- [x] So 14 mức giá thực đơn với mốc 35.000đ.
- [x] Hồ sơ phường Cầu Giấy có đường dẫn sang phần nghiên cứu.
- [x] Nhận định cho Cầu Giấy: nhiều văn phòng nhưng nguồn cung quán đã cao, nên cân nhắc kỹ trước khi mở thêm.
- [x] Ghi giới hạn của nguồn.
- [x] Hiện nhu cầu, mong muốn của ba nhóm khách và nhận định ngay trong hồ sơ Cầu Giấy, có ghi là giả định.
- [ ] Đưa bảng và nhận định vào báo cáo, slide.

**Không tự tạo phiếu hay số liệu khách hàng.**

**Xong khi:** người xem đọc được khách ở Cầu Giấy cần gì, muốn gì ngay từ hồ sơ phường, và biết từng ý lấy từ đâu.

## 5. P0: Triển khai trực tuyến trên Vercel

**Đang chạy:** <https://vietmarketmap.vercel.app>, tự triển khai từ `main`. Cách dựng lại từ đầu: [tao-du-an-vercel.md](tao-du-an-vercel.md) và [deploy-vercel.md](deploy-vercel.md). Vercel không chạy Docker Compose và không có PostGIS, nên Docker chỉ dùng trên máy.

| Phần | Nơi chạy | Ghi chú |
| --- | --- | --- |
| `frontend/` | Dự án Vercel `vietmarketmap` | Địa chỉ công khai duy nhất đưa cho người xem |
| `backend/` | Dự án Vercel riêng, cùng repo | Từ chối yêu cầu không có khóa nội bộ |
| PostGIS | Neon, vùng Singapore | Gói miễn phí 1 GB; database 115 MB lúc đo 27/12 |
| Tệp dữ liệu | Vercel Blob riêng tư | 12 tệp, 33 MB; không có danh bạ, giá thuê, giá bán |

### 5.1 Đối chiếu với giới hạn của Vercel

Đo ngày 27/12/2026 với đủ dữ liệu, trong môi trường giả Vercel trên máy.

| Hạng mục | Đang có | Giới hạn | Kết luận |
| --- | --- | --- | --- |
| Thư viện backend (không gồm dev) | 274 MB | 500 MB cho Python | Đủ |
| RAM backend | cao nhất 303 MB khi tính vùng phục vụ | 2 GB (Hobby) | Đủ |
| `/api/v1/regions` | 3,1 MB lúc đo, sau đó đã giản lược ranh giới tỉnh | 4,5 MB mỗi phản hồi | Đủ |
| `/api/v1/pois` (8.000 điểm) | 1,9 MB | 4,5 MB | Đủ |
| `/api/v1/roads` (tối đa 8.000 đường) | 3,7 MB | 4,5 MB | Đủ |
| Truyền dữ liệu từ database | khoảng 5 MB mỗi lần mở bản đồ (ước tính) | 5 GB/tháng (Neon miễn phí) | CDN giữ một ngày các dữ liệu dùng chung |

### 5.2 Đã xong

- [x] Hai dự án Vercel, vùng `sin1`; biến môi trường nhập trong phần cài đặt, không ghi vào Git.
- [x] Database trên Neon: PostGIS 3.6, migration `0016`, 14.729 điểm, 208.148 đường, 161 địa bàn.
- [x] Backend tự tải tệp dữ liệu và đối chiếu mã SHA-256; thiếu tệp thì báo rõ.
- [x] Gọi thẳng API không có khóa thì bị từ chối (thử 28/12: mã 403).
- [x] Đăng ký, đăng nhập, lưu dự án, tải PDF, trả tiền thử và IPN của VNPay đều chạy trên trang thật (27–28/12).
- [x] CDN không lưu trang có đăng nhập, dự án, đơn hàng và câu trả lời "chưa có dữ liệu" (có test).
- [x] Bản đồ WeMap hiện trên trang thật. Lần mở đầu có lúc hơn 8 giây mới thấy nền.

### 5.3 Cần thử trước buổi bảo vệ

- [ ] Mở trang bằng cửa sổ ẩn danh, trên 4G và trên điện thoại thật; WeMap hiện đủ nền.
- [ ] Đi hết kịch bản mục 10, gồm cả PDF và Excel.
- [ ] Đo lần mở đầu sau khi để yên hơn 5 phút và lần mở tiếp theo; ghi vào báo cáo.
- [ ] Trước giờ bảo vệ 10 phút, mở sẵn trang và tạo thử một PDF để đánh thức hệ thống: lần tạo PDF đầu tiên sau khi triển khai từng mất 43 giây.

### 5.4 Vận hành và bảo mật

- [ ] Giới hạn token WeMap theo tên miền của trang thật.
- [ ] Tài khoản database riêng cho ứng dụng, chỉ có quyền cần thiết.
- [ ] Sao lưu database, thử khôi phục một lần.
- [ ] So số dòng từng bảng trên Neon với máy, rồi chạy `python -m tests.accept_hanoi` trỏ vào Neon.
- [ ] Bản xem thử (Preview) dùng database riêng, ví dụ một nhánh Neon.
- [ ] Xem log Vercel: không có lỗi 500, không lộ token hay mật khẩu.
- [ ] Theo dõi hạn mức Vercel, Neon và Blob; Blob vượt 10 GB truyền tải mỗi tháng thì bị khóa 30 ngày.
- [ ] Thử quay về bản triển khai trước.
- [ ] Đọc điều khoản gói Hobby: có cho dùng với sản phẩm bán gói dịch vụ không.
- [ ] Hạn mức gọi WeMap phía máy chủ (`wemap_budget.py`) đếm trong bộ nhớ, không dùng chung giữa các phiên bản chạy. Chỉ cần sửa nếu bật WeMap phía máy chủ; hiện đang tắt.

**Nguồn:** [giới hạn Vercel Functions](https://vercel.com/docs/functions/limitations), [FastAPI trên Vercel](https://vercel.com/docs/frameworks/backend/fastapi), [gói Neon](https://neon.com/docs/introduction/plans).

**Xong khi:** người ngoài nhóm mở link bằng điện thoại và tự đi hết kịch bản ở mục 10.

## 6. Giao diện và phân tích

### 6.1 P0: Phần đã cam kết trong báo cáo

Lấy từ `PLAN.md` và [mapping-bao-cao.md](reports/mapping-bao-cao.md). Mục có ⭐ là bắt buộc nghiệm thu theo `PLAN.md`. Bỏ mục nào thì ghi lý do vào phần hạn chế của báo cáo.

- [x] ⭐ **Tìm theo tiêu chí:** lưới Cầu Giấy lọc theo số quán tối đa và khoảng cách tới trường; danh sách phường lọc theo số quán. Không có kết quả thì báo rõ.
- [x] ⭐ **Lưới 250 m của Cầu Giấy:** có trên bản đồ chính (lớp WeMap SDK và bản đồ nội bộ) và trong Studio: điểm số, tô màu, lọc, thẻ chi tiết từng ô, đặt cửa hàng A vào ô. Máy thiếu `coffee.json` thì chạy `docker compose exec backend python -m pipelines.coffee_grid`.
- [x] Xem lại lớp lưới trên **nền WeMap trực tuyến** với token thật (27/12/2026): lưới, thẻ ô, đổi nền đều chạy; đã sửa lỗi thẻ tìm địa chỉ WeMap che thẻ ô.
- [x] Chụp ảnh lớp lưới trên nền WeMap trực tuyến cho báo cáo.
- [x] ⭐ Ô có độ tin cậy thấp: viền nét đứt, nhãn "Ít tín hiệu" hoặc "Thiếu điểm hút khách".
- [x] Đo khoảng cách đường thẳng giữa hai điểm A, B trên bản đồ (nét đứt, số ở tab Vị trí), cả hai chế độ bản đồ.
- [x] Bộ lọc theo ngành, nhóm khách, năm, nguồn: nhóm khách ở tab Chọn; ngành, nguồn và năm nguồn ghi nhận ở Thị trường mở rộng (bản đồ và Studio). Dân số chỉ có năm 2025 và điểm quan tâm chỉ có OSM nên ghi rõ thời điểm, không làm bộ lọc giả.
- [x] Bước **Xác minh**: tab Vị trí lập 6 điều cần kiểm tra ở điểm A từ dữ liệu quanh đó, ghi kết quả từng mục và lưu cùng dự án.
- [x] Luồng 4 bước Chọn – Khám phá – So sánh – Xác minh liền mạch: tab **Chọn** nhận nhóm khách và ngân sách một ly, gợi ý phường, so sánh 5 phường đầu bằng một nút; lựa chọn theo sang hồ sơ, danh sách xác minh và dự án đã lưu. Ngành hàng cố định là cà phê mang đi.
- [x] Hiện địa chỉ gần điểm A, B bằng `weGeoCoderProvider(...).reverse(...)` của WeMap; bản đồ nội bộ chỉ có tọa độ. Đã ghi vào `/privacy`. Mỗi lần đặt điểm tốn một lượt gọi WeMap.

**Xong khi:** mỗi mục có ảnh chụp và dòng tương ứng trong `mapping-bao-cao.md` đã cập nhật.

### 6.2 P1: Hoàn thiện

- [x] **Giảm rối khi mở trang:** điểm quan tâm và doanh nghiệp gom cụm có số, bấm thì phóng to, trên cả WeMap và bản đồ nội bộ. Lớp doanh nghiệp tắt lúc mở trang, bật bằng **Hiện toàn thành phố** hoặc `?companies=all`. Bật nhiều lớp cùng lúc thì cụm của các lớp vẫn có thể đè lên nhau.
- [x] Kiểm tra các khối mới (Thị trường mở rộng, cà phê, lưới) theo hệ thiết kế chung và trên khổ 390px: ba tệp CSS dùng chung token màu, bỏ thẻ lồng nhau; cụm thị trường không đè nhau; bảng tra cứu đọc dọc trên điện thoại; tab Nhu cầu và giá có liên kết nhảy nhanh.
- [x] **Thống nhất hai trang:** dùng chung token màu, font, thành phần (`app.css`) và thanh điều hướng (`partials/topbar.html`).
- [x] **Đưa WeMap vào Studio:** tab Mặt bằng có bản đồ WeMap: đặt, kéo từng mặt bằng, vòng bán kính theo ô nhập. SDK chỉ nạp khi mở tab này; không có khóa hoặc WeMap lỗi thì báo rõ và vẫn nhập tọa độ.
- [x] Đường dẫn qua lại: cả sáu tab của Phân tích mở được đúng phường, mặt bằng, ô lưới, hồ sơ hoặc điểm trên bản đồ. Từ bản đồ mang được phường, nhóm so sánh, cửa hàng A, các điểm gợi ý và ô lưới sang Phân tích.
- [x] Hướng dẫn nhanh 4 bước ở đầu tab Chọn: mở sẵn khi chưa đăng nhập, thu gọn khi đã đăng nhập; không lưu gì vào trình duyệt.
- [x] Tab Hồ sơ lúc chưa chọn phường: có hướng dẫn và nút mở phường thí điểm Cầu Giấy.
- [x] Sửa nhãn dân số còn hiện chữ thô "reference" thành "Tham chiếu".
- [x] Vẽ vòng 400 m, 800 m đường thẳng quanh cửa hàng A, kèm số quán và độ dài đường ở tab Vị trí.
- [x] Chỉ đường và vùng phục vụ không còn gắn điểm vào mảnh đường lẻ của OSM (trước đó 7/62 cặp ô và điểm hút khách ở Cầu Giấy không ra tuyến đi bộ, nay còn 1).
- [x] Hiện khoảng trống thị trường trên bản đồ: chọn **Khoảng trống quán cà phê** ở nhóm Tô màu địa bàn. 55 phường OSM chưa ghi quán nào để màu xám.
- [x] Bấm điểm hút khách gần nhất ở thẻ ô lưới để chỉ đường từ đó tới ô (WeMap ô tô; bản đồ nội bộ dùng đi bộ OSM).
- [x] Quay về cấp hành chính cao hơn bằng đường dẫn ở đầu hồ sơ; có nút xem các địa bàn cấp dưới.
- [x] Thẻ ô lưới tách điểm thành hai phần: hút khách (tối đa 60) và ít cạnh tranh (tối đa 40).
- [x] Chú giải ghi năm dân số và ngày chụp dữ liệu điểm. Riêng lưới 250 m chưa ghi vì tệp lưới không lưu ngày chụp.
- [x] Ngày của dữ liệu điểm phải là 18/12/2026, ngày của bản chụp OSM, không phải ngày nạp 24/12. Đã sửa lệnh nạp và trang thật (28/12/2026). Máy của thành viên đã nạp dữ liệu trước ngày này thì chạy: `UPDATE pois SET observed_at='2026-12-18' WHERE source_id='osm_pois' AND observed_at='2026-12-24' AND NOT verified;`
- [x] Bản đồ toàn quốc: đủ dân số 34 tỉnh. Quán, trường, văn phòng, bến xe chỉ có ở Hà Nội, nơi khác hiện "chưa có dữ liệu".
- [ ] Kiểm tra trên điện thoại và máy tính bảng thật, Safari và Firefox; đã xem ở khổ 1440, 1280, 768, 390px trên Chrome.
- [ ] Khả năng tiếp cận: đi hết luồng chính chỉ bằng bàn phím và thử trình đọc màn hình.
- [x] Trang lỗi tiếng Việt cho 404, 500 và khi mất kết nối dữ liệu; không hiện chi tiết kỹ thuật.
- [ ] Rà trạng thái đang tải và lỗi trong từng khối cho nhất quán.
- [x] PDF có bản đồ: báo cáo cà phê vẽ toàn lưới Cầu Giấy; PDF của dự án đã lưu có nền WeMap, không chụp được thì vẽ từ OSM và ghi rõ. Báo cáo chung của Studio vẫn chỉ có bảng.

## 7. P1: Mô hình và dữ liệu

### 7.1 Làm cho điểm số thuyết phục

Với trọng số mặc định, 126 xã/phường chia thành: 5 nơi nên khảo sát tiếp, 66 nơi điểm dưới 60, 55 nơi chưa đủ dữ liệu. Cầu Giấy hạng 11/71 với 55,7 điểm, thuộc nhóm dưới 60.

- [x] Xem lại ngưỡng và cách gọi tên nhãn. Giữ mốc 60; đổi "Không đề xuất" thành "Điểm dưới ngưỡng 60", mỗi nơi có một dòng lý do.
  - Mốc 60 do nhóm tự đặt để rút gọn danh sách, chưa được kiểm định; giao diện ghi rõ điều này.
  - Số nơi đạt mốc: 55 điểm có 11 nơi, 60 điểm có 5 nơi, 65 điểm có 3 nơi. Không hạ mốc để Cầu Giấy lọt vào danh sách.
- [x] Chỉ tiêu nhu cầu trực tiếp: ẩn thanh trọng số khi không địa bàn nào có số liệu, kèm dòng giải thích. Tỷ trọng thật là 40/33/27% và hiện trên màn hình.
- [x] Tách "điểm thấp" với "chưa đủ dữ liệu để kết luận". Cả 55 nơi chưa đủ dữ liệu là do OSM chưa ghi quán cà phê nào.
- [x] Đưa ba điểm trên vào báo cáo, nhất là việc Cầu Giấy được chọn thí điểm nhưng không vượt mốc.
- [x] Phân tích độ nhạy: đổi từng trọng số ±20%, 7 kịch bản; Hà Đông, Nghĩa Đô, Bạch Mai, Tương Mai luôn ở nhóm 5 đầu. `PLAN.md` đã sửa theo mã (trước ghi ±10 điểm phần trăm, top 10); báo cáo thì chưa.
- [ ] Giải thích thống nhất các loại điểm: nay có thêm điểm lưới Cầu Giấy, hạng cà phê và hạng áp lực cạnh tranh. [user-guide.md](user-guide.md) mục 3 đã phân biệt phần lớn; cần đưa vào báo cáo và thống nhất loại nào dùng khi demo.

### 7.2 Kiểm chứng

- [x] Tách cửa hàng chuỗi khỏi đầu vào rồi tính lại điểm, ở cả hai mức lưới và xã/phường.
- [x] So với mốc tham chiếu và công bố cả kết quả không tốt.

| Phép thử | Mô hình | Mốc so sánh |
| --- | --- | --- |
| Lưới Cầu Giấy, 17 ô đầu | 1/10 điểm chuỗi (10%) | 23,3% diện tích |
| Hà Nội, 25 địa bàn đầu | 145/251 bản ghi chuỗi (57,8%) | Xếp theo mật độ dân số: 177/251 (70,5%) |

**Cả hai phép thử, mô hình đều thua mốc so sánh.** Đây là câu dễ bị hỏi nhất khi bảo vệ.

- [x] Viết phần giải thích: [customer-study.md](customer-study.md#vì-sao-mô-hình-thua-cách-xếp-theo-dân-số), và mục "Vì sao mô hình thua cách xếp theo dân số?" trong Studio.
- [x] Thử bỏ phần trừ điểm cạnh tranh: 145 lên 176/251, gần bằng mật độ dân số (177). Phần thua gần như chỉ do điểm trừ này. Giữ nguyên trọng số.
- [x] Rà giao diện và tài liệu: không chỗ nào gọi điểm là "dự báo". Tab Xếp hạng ghi "sàng lọc sơ bộ".
- [ ] Đưa bảng và phần giải thích vào slide (báo cáo đã có); cũng không dùng chữ "dự báo" ở đó.

### 7.3 Đối chiếu địa điểm

Nhóm không đi thực địa. Thay bằng [đối chiếu trực tuyến](doi-chieu-truc-tuyen.md): 464/1.277 quán OSM có tên ở Hà Nội và 20/49 quán ở Cầu Giấy có nguồn thứ hai.

- [x] Ghi tỷ lệ này vào báo cáo, nói rõ đây không phải xác minh tại chỗ: phường Cầu Giấy vẫn có 0/356 điểm đã xác minh.
- [x] Nêu trong phần hạn chế: mới duyệt 51 trên 10.329 hồ sơ công ty có mốc.

### 7.4 Thử với người dùng

- [ ] Mời khoảng 5 người ngoài nhóm, ưu tiên người đang bán hoặc định mở quán.
- [ ] Giao 3 nhiệm vụ: tìm phường, chọn một vị trí, giải thích vì sao vị trí đó được gợi ý. Người hướng dẫn không nhắc.
- [ ] Ghi số người làm được, thời gian, chỗ vướng; sửa lỗi nặng nhất rồi nêu trước và sau trong báo cáo.

### 7.5 Nguồn và giấy phép

- [x] [data-sources.md](data-sources.md) có đủ nguồn đang dùng, đánh giá theo 7 tiêu chí (28/12/2026).
- [ ] Phần lớn hồ sơ công ty thiếu ngành (17.312/19.007 lúc rà 25/12): đếm lại, bổ sung được bao nhiêu thì ghi rõ, còn lại hiện "chưa rõ".
- [ ] Ghi công WeMap và OpenStreetMap ở mọi bản đồ, PDF, Excel.

## 8. P1: Chất lượng kỹ thuật

- [ ] **Cả nhóm dùng chung gói `VietMarket-Hanoi-10329`** (không có trên Git), cách nạp ở [market-expansion.md](market-expansion.md#dùng-gói-vietmarket-hanoi-10329-của-nhóm). Không có gói thì dựng lại từ dữ liệu mở theo [market-expansion.md](market-expansion.md#dựng-từ-dữ-liệu-mở-khi-không-có-gói-của-nhóm); bản dựng lại không có giá thuê, giá bán.
- [x] CI chạy xanh trên GitHub (commit `b2f0b06`).
- [x] Sửa đường dẫn huy hiệu CI ở đầu README.
- [ ] Bảo vệ nhánh `main`: cần CI xanh và một người duyệt.
- [x] Giảm thời gian tải địa giới: ranh giới tỉnh và cả nước giản lược khoảng 100 m, còn khoảng 425 KB sau nén (trước là 1.092 KB); ranh giới phường giữ nguyên.
- [x] Đo thời gian phản hồi trên trang thật (28/12/2026, 6 lần mỗi loại, gồm cả đường truyền), trung vị: hồ sơ 0,48 giây, tìm kiếm 0,62 giây, phân tích vị trí 1,04 giây.
- [x] Tiêu đề bảo mật cho frontend: CSP, chống nhúng khung, chống đoán kiểu nội dung (`frontend/app/security.py`). Mọi kịch bản e2e tự hỏng nếu CSP chặn thứ gì.
- [ ] Test trình duyệt cho bản đồ WeMap với style giả: Marker, đổi nền không mất lớp, vẽ vùng.
- [x] Test không còn đọc `.env` của máy (`tests/conftest.py` ở cả hai ứng dụng).
- [ ] `mypy` trong Docker trên Windows báo "Bus error": đã có cách tránh (`--cache-dir=/tmp/mypy`), nên đặt sẵn trong cấu hình.
- [ ] Chạy thử README và [submission.md](submission.md) trên một máy sạch; mỗi thành viên tự chạy được một lần.
- [ ] Thêm giấy phép mã nguồn (`LICENSE`), tách với giấy phép dữ liệu.

## 9. P0: Hồ sơ nộp và bảo vệ

### 9.1 Báo cáo

- [x] Báo cáo bài tập lớn: Word, PDF và ảnh (36 hình) ở `docs/reports/bao-cao-cuoi-ky/` (28/12/2026).
- [x] Điền bìa và tỷ lệ đóng góp trong báo cáo.
- [x] Ảnh chụp cho từng tính năng, che token.
- [x] Bảng đánh giá theo yêu cầu đề tài: Đạt, Một phần; nêu căn cứ (Bảng 31 và 32 của báo cáo).
- [ ] Tài liệu tham khảo [1]–[11] đủ đường dẫn.
- [ ] Đối chiếu số tỉnh, số xã toàn quốc với nguồn chính thức.
- [x] Rà lại toàn bộ `mapping-bao-cao.md` theo mã đang chạy (28/12/2026).
- [x] Đánh dấu lại `PLAN.md` (28/12/2026): còn 28 mục mở, phần lớn là báo cáo, slide, video và vài phần chưa làm có ghi rõ thiếu gì.
- [x] Mục hạn chế và hướng phát triển viết thẳng thắn.

### 9.2 Tài liệu và trình bày

- [ ] Thêm ảnh từng bước vào [user-guide.md](user-guide.md); phần chữ và bảng xử lý lỗi đã có.
- [ ] Slide: vấn đề → khách hàng → demo → WeMap → mô hình điểm và kiểm chứng → mô hình kinh doanh → hạn chế.
- [ ] Video 3–5 phút, dùng làm phương án dự phòng khi mất mạng.
- [ ] Mỗi người trình bày được phần mình làm và hiểu tổng thể.

### 9.3 Đóng góp của từng người

Một tài khoản đang có 251/270 commit (tính cả commit gộp).

- [ ] Ghi bảng đóng góp thật, gồm cả việc ngoài mã: thu thập và đối chiếu dữ liệu, tổng hợp nguồn, báo cáo, thiết kế.
- [ ] Từ nay mỗi người commit phần mình làm bằng tài khoản của mình, qua PR.
- [ ] Không sửa lịch sử Git để làm đẹp số liệu.

## 10. Kịch bản demo

Kịch bản chính, viết theo trang thật: [kich-ban-demo.md](kich-ban-demo.md).

- [x] Viết các bước, số liệu sẽ thấy, hạn chế phải nói và cách xử lý khi lỗi.
- [ ] Tập trọn một lần trên trang thật, bấm giờ.
- [ ] Quay video dự phòng.

## 11. Câu hỏi nên chuẩn bị

| Câu hỏi | Cần có để trả lời |
| --- | --- |
| Hệ thống này là thương mại điện tử ở chỗ nào? | Luồng gói dịch vụ, thanh toán (mục 3) |
| Ai trả tiền, vì sao không dùng Google Maps? | [business-model.md](business-model.md) mục 4 và 5 |
| Mô hình thua cả cách xếp theo dân số, vậy dùng để làm gì? | Bỏ điểm trừ cạnh tranh thì mô hình ngang cách xếp theo dân số (7.2). Nhóm giữ điểm trừ vì người mới mở quán cần tránh nơi đã nhiều quán. Thêm độ ổn định ở 7.1 |
| Khách hàng cần gì, sao không khảo sát? | Bảng nhu cầu – mong muốn có nguồn (mục 4), kèm giới hạn của nguồn thứ cấp |
| Dữ liệu lấy ở đâu, có được phép dùng không? | [data-sources.md](data-sources.md): bảng nguồn, giấy phép và các rủi ro đang xử lý |
| WeMap dùng vào những việc gì? | Bản đồ nền, tìm địa chỉ, chỉ đường ô tô; nêu rõ phần nào dùng OSM |
| Vì sao chỉ có Hà Nội? | Phạm vi đề bài là một tỉnh; quy trình nạp dữ liệu để mở rộng |
| Dữ liệu cá nhân của khách được bảo vệ thế nào? | Trang `/privacy`, tự xóa tài khoản, bảng đối chiếu luật trong [legal.md](legal.md) |
| Đã có ai dùng thử chưa? | Kết quả thử với người dùng (7.4) |
| Người dùng tự gọi API để bỏ qua trả phí được không? | Kiểm tra quyền ở backend (3.2) |

## 12. P2: Nếu còn thời gian

- [ ] Quên mật khẩu và xác minh email.
- [ ] Mã giảm giá hoặc dùng thử Pro có thời hạn.
- [ ] Trang quản trị: người dùng, đơn hàng, doanh thu thử nghiệm.
- [ ] Chia sẻ dự án bằng đường dẫn chỉ xem.
- [ ] Thêm ngành hàng có phân tích riêng, không chỉ đổi bộ lọc.

## 13. Thứ tự làm

1. **Chốt quyết định** ở mục 2 và duyệt ba trang chính sách.
2. **Thử trang thật** trên điện thoại và 4G (5.3), siết token và database (5.4).
3. **Thử với người dùng** (7.4), sửa lỗi nặng nhất.
4. **Đóng băng tính năng,** rồi mới chụp ảnh, làm slide, quay video.
5. **Tập demo** trên trang thật, có video dự phòng.

**Nếu thiếu thời gian,** bỏ mục 12 trước, rồi các mục còn mở ở 6.2 và 8.

## 14. Kiểm tra lần cuối trước khi nộp

- [ ] Link trực tuyến mở được trên máy lạ và điện thoại.
- [ ] Luồng đăng ký → thanh toán → dùng Pro → lưu → xuất PDF chạy trọn.
- [x] Trang điều khoản, bảo mật, hoàn tiền mở được từ chân trang trên link trực tuyến.
- [ ] Không còn dữ liệu demo hoặc số liệu không có nguồn.
- [ ] Không có token, mật khẩu, dữ liệu danh bạ nội bộ trong Git, ảnh, slide, video.
- [ ] CI xanh, README đúng, bảng nghiệm thu đủ.
- [ ] Số liệu trong slide, báo cáo và hệ thống khớp nhau.
