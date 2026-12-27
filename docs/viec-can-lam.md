# Việc còn lại để hoàn thiện VietMarket Map

**Rà ngày 27/12/2026**, trên mã nguồn `main` tại commit `dfce034` (CI trên GitHub đạt). File này gom mọi việc còn thiếu vào một chỗ. Chi tiết kỹ thuật cũ vẫn ở [PLAN.md](../PLAN.md); trạng thái từng mục báo cáo ở [mapping-bao-cao.md](reports/mapping-bao-cao.md).

> Lần rà này đọc mã và tài liệu, **chưa mở thử các lớp mới** vì máy thiếu gói dữ liệu của chúng (xem 8). Số liệu của các lớp đó lấy từ tài liệu nhóm.
>
> File báo cáo gốc tuần 1–5 không có trên máy lúc rà. Nhóm cần đối chiếu lại danh sách này với báo cáo đó trước khi chia việc.

**Mức ưu tiên**

- **P0**: thiếu thì hở ngay trọng tâm môn học hoặc đề bài.
- **P1**: cần để sản phẩm chỉn chu và trả lời được câu hỏi khi bảo vệ.
- **P2**: làm khi P0 và P1 đã xong.

**Đường nhanh: nếu chỉ kịp 5 việc**

| Thứ tự | Việc | Bản tối thiểu chấp nhận được |
| --- | --- | --- |
| 1 | Duyệt nội dung chính sách (3.6); VNPay (3.3) đã xong | Nhóm đã đọc và đồng ý ba trang |
| 2 | Bản chạy trên Vercel (mục 5) | Một link HTTPS mở được trên điện thoại; làm bước thử 5.2 trước tiên |
| 3 | Chốt giá gói (3.2); so sánh đối thủ (3.5) đã xong | Bảng giá đề xuất, bảng so sánh |
| 4 | Xác minh 30–50 quán ở Cầu Giấy (7.3) | Tỷ lệ còn mở, đúng vị trí, có ngày kiểm tra |
| 5 | Lời giải thích cho kết quả kiểm chứng yếu (7.2) | Nửa trang trong báo cáo và một slide |

Mục 6.1 và mục 9 vẫn bắt buộc cho nghiệm thu, làm xen kẽ với 5 việc này.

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
| Xuất báo cáo | PDF và Excel trong Studio; PDF kèm bản đồ lưới Cầu Giấy |
| Thị trường mở rộng | 67.599 bản ghi điểm kinh doanh, có cụm, bản đồ nhiệt, tra cứu; chưa xác minh |
| Tài khoản và gói dịch vụ | Đăng ký, đăng nhập, bảng giá, phân quyền Miễn phí/Pro ở backend, mua gói qua VNPay sandbox |
| Dự án đã lưu | Lưu, mở lại, đổi tên, xóa; dùng được trên máy khác sau khi đăng nhập |
| Chính sách | Điều khoản, bảo mật, thanh toán và hoàn tiền; mở từ chân trang, đăng ký, thanh toán. Đối chiếu luật: [legal.md](legal.md) |
| Nhu cầu và mong muốn | Ba nhóm khách, mức giá, nguồn và giới hạn trong Studio, tab Nhu cầu và giá |
| Mô hình kinh doanh | Canvas và 5 giả định cần kiểm chứng: [business-model.md](business-model.md) |
| Bản nộp ngoại tuyến | [submission.md](submission.md), chạy bằng `compose.submit.yml` |

## 2. Quyết định cần chốt trước

Tài liệu và mã đang nói khác nhau ở các điểm sau. Chốt sớm để tránh bị hỏi mà mỗi người trả lời một kiểu.

- [x] **Khảo sát:** không phát phiếu, dùng nguồn thứ cấp (mục 4). `PLAN.md` đã đổi theo: bỏ mục tiêu 100 phiếu và chỉ số D, công thức còn `S = 0,40Q + 0,33A − 0,27C`.
- [ ] Sửa báo cáo tuần 1–5 cho khớp: bỏ bảng hỏi, mục tiêu 100 phiếu, kết quả khảo sát và chỉ số D; điểm tin cậy còn 3 tiêu chí.
- [ ] **Vùng phục vụ:** `PLAN.md` ghi "Không làm isochrone", nhưng tính năng này đã có. *Đề xuất: giữ tính năng, sửa `PLAN.md` và báo cáo.*
- [ ] **Công thức lưới 250 m:** mã dùng 60% điểm hút khách trong 400 m + 40% ít cạnh tranh, không có dân số; `PLAN.md` ghi `S = 0,40Q + 0,33A − 0,27C`. Cách chuẩn hóa cũng khác: mã chia cho giá trị lớn nhất, kế hoạch ghi percentile rank. *Đề xuất: sửa `PLAN.md` và báo cáo theo mã, ghi lý do không chia dân số xuống ô.*
- [ ] **Chế độ WeMap khi demo:** tài liệu nhóm ghi nền trực tuyến từng bị 403 nên bản nộp mặc định dùng nền nội bộ. Lần thử ngày 25/12 với token trong `.env`, nền trực tuyến tải được. *Đề xuất: demo bằng WeMap trực tuyến vì đề bài yêu cầu WeMap; nền nội bộ làm dự phòng. Kiểm tra lại quyền của token.*
- [ ] **Nguồn giá đồ uống:** [customer-study.md](customer-study.md) dùng báo cáo iPOS 2024 (52,3% chọn dưới 35.000đ), [research-hanoi.md](research-hanoi.md) dùng báo cáo nửa đầu 2026 (29,44%). *Đề xuất: chọn một nguồn chính, giải thích vì sao hai số khác nhau.*
- [ ] **Quy tắc JavaScript:** `PLAN.md` ghi chỉ có `map.js`, `CLAUDE.md` ghi 5 tệp, thực tế đã có 11 tệp. *Đề xuất: sửa cả hai tài liệu theo mã.*
- [ ] **Thư viện PDF:** kế hoạch ghi WeasyPrint, mã dùng ReportLab. *Đề xuất: giữ ReportLab, sửa tài liệu.*
- [ ] **Chỉ đường:** WeMap hiện chỉ trả tuyến ô tô; đi bộ và xe máy dùng mạng OSM. *Đề xuất: gửi câu hỏi cho WeMap, trong lúc chờ thì ghi rõ giới hạn.*
- [ ] Chốt ngày bảo vệ, ngày đóng băng tính năng.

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
- [ ] **Nhóm chốt giá.** Đang để tạm Pro 149.000đ/tháng, gắn nhãn "giá đề xuất". Sửa ở `backend/app/services/plans.py`.
- [ ] Gói Doanh nghiệp mới khác Pro ở phần mô tả "hỗ trợ riêng": thêm quyền lợi thật hoặc nói rõ là gói tương lai.

Trên máy chưa có khóa VNPay, cấp Pro để demo bằng lệnh: `docker compose exec backend python -m pipelines.grant_plan <email> --days 30`.

Bản nộp ngoại tuyến (`compose.submit.yml`) đang mở toàn bộ tính năng bằng `PLANS_ENFORCED=false`, để hướng dẫn chấm của nhóm vẫn chạy.

- [ ] Quyết định bản nộp có bật giới hạn gói không. Nếu không bật, người chấm sẽ không thấy phần phân quyền.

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
- [x] Canvas ghi cùng giá đề xuất với trang bảng giá. Nhóm chốt giá khác (3.2) thì sửa cả mục 5 của tài liệu.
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

- [x] Tổng hợp nguồn đã công bố: iPOS và Nestlé, hai nghiên cứu của Q&Me, điểm đánh giá công khai trên Foody; có đường dẫn và giới hạn.
- [x] Bảng tách **nhu cầu** và **mong muốn** cho ba nhóm: văn phòng, người học, người đi lại; ghi rõ là giả định.
- [x] So 14 mức giá thực đơn với mốc 35.000đ.
- [x] Hồ sơ phường Cầu Giấy có đường dẫn sang phần nghiên cứu.
- [x] Nhận định cho Cầu Giấy: nhiều văn phòng nhưng nguồn cung quán đã cao, nên cân nhắc kỹ trước khi mở thêm.
- [x] Ghi giới hạn của nguồn.
- [x] Hiện nhu cầu, mong muốn của ba nhóm khách và nhận định ngay trong hồ sơ Cầu Giấy, có ghi là giả định.
- [ ] Đưa bảng và nhận định vào báo cáo, slide.
- [ ] Kiểm tra điều khoản của Foody trước khi công khai phần điểm đánh giá.

**Không tự tạo phiếu hay số liệu khách hàng.**

**Xong khi:** người xem đọc được khách ở Cầu Giấy cần gì, muốn gì ngay từ hồ sơ phường, và biết từng ý lấy từ đâu.

## 5. P0: Triển khai trực tuyến trên Vercel

**Phần mã đã chuẩn bị xong** và đã thử trên máy trong điều kiện giống Vercel. Còn lại là việc cần tài khoản của nhóm: chủ repo tạo dự án theo [tao-du-an-vercel.md](tao-du-an-vercel.md), người giữ dữ liệu làm theo [deploy-vercel.md](deploy-vercel.md). Link mong muốn: `https://vietmarketmap.vercel.app`.

Vercel chạy được cả hai ứng dụng FastAPI, nhưng **không chạy Docker Compose và không có sẵn PostGIS**. Docker Compose vẫn dùng để phát triển trên máy.

| Phần | Nơi chạy | Ghi chú |
| --- | --- | --- |
| `frontend/` | Dự án Vercel thứ nhất | Địa chỉ công khai duy nhất đưa cho người xem |
| `backend/` | Dự án Vercel thứ hai, cùng repo | Chỉ nhận yêu cầu từ frontend |
| PostGIS | Neon, vùng Singapore | Gói miễn phí 1 GB; database hiện 115 MB |
| Tệp trong `data/` mà backend đọc lúc chạy | Kho tệp riêng tư, ví dụ Vercel Blob | 14 tệp, 40 MB sau khi nén; không đưa lên Git |

### 5.1 Đối chiếu với giới hạn của Vercel

Đo lại ngày 27/12/2026 với đủ dữ liệu, trong môi trường giả Vercel trên máy.

| Hạng mục | Đang có | Giới hạn | Kết luận |
| --- | --- | --- | --- |
| Thư viện backend (không gồm dev) | 274 MB | 500 MB cho Python | Đủ |
| RAM backend | cao nhất 303 MB khi tính vùng phục vụ | 2 GB (Hobby) | Đủ |
| `/api/v1/regions` | 3,1 MB | 4,5 MB mỗi phản hồi | Đủ nhưng sát, nên giảm |
| `/api/v1/pois` (8.000 điểm) | 1,9 MB | 4,5 MB | Đủ |
| `/api/v1/roads` (tối đa 8.000 đường) | 3,7 MB | 4,5 MB | Đủ, đã hạ mức tối đa từ 10.000 |
| Truyền dữ liệu từ database | khoảng 5 MB mỗi lần mở bản đồ (ước tính từ hai dòng trên) | 5 GB/tháng (Neon miễn phí) | Đã cho CDN giữ một ngày các dữ liệu dùng chung |

### 5.2 Làm trước: thử nhanh để biết có đi tiếp được không

- [ ] **Quyền repo:** repo thuộc tài khoản cá nhân `PhamDucc`. Theo tài liệu Vercel, chỉ chủ repo tạo được dự án từ repo cá nhân, cộng tác viên thì không. Chủ repo tạo dự án, hoặc chuyển repo. Nếu repo để riêng tư, gói Hobby chỉ triển khai commit của chính chủ tài khoản Vercel.
- [ ] Đọc điều khoản gói Hobby xem có cho dùng với sản phẩm bán gói dịch vụ không; các trang tài liệu đã xem không nêu rõ.
- [x] Vùng phục vụ không còn dùng `rasterio` (thư viện cần `libexpat1`, Vercel có thể không có). Thay bằng `services/raster.py`; so 8 vùng trên mạng đường thật, lệch nhiều nhất 0,002% diện tích.
- [ ] Đặt hạn cho bước thử này. Không qua được thì dùng **phương án dự phòng**: frontend trên Vercel, backend và PostGIS chạy Docker trên một máy chủ có HTTPS.

### 5.3 Database trên Neon

- [x] Đã tạo dự án Neon ở Singapore, PostGIS 3.6, migration `0016` (27/12/2026).
- [ ] Chạy `alembic upgrade head` bằng **địa chỉ kết nối trực tiếp** (không có `-pooler`). Không chạy migration mỗi lần ứng dụng khởi động như Docker đang làm.
- [x] Sao dữ liệu từ máy theo [deploy-vercel.md](deploy-vercel.md#1-database-trên-neon). Lệnh đã thử trên database tạm với tài khoản thường: đủ dòng, đủ trigger, không mang theo tài khoản người dùng. Đã chép 14.729 điểm, 208.148 đường, 161 địa bàn; **chưa chép danh bạ công ty**, chờ trưởng nhóm đồng ý.
- [ ] So số dòng từng bảng với database trên máy, rồi chạy `python -m tests.accept_hanoi` trỏ vào Neon.
- [x] Kết nối hợp với pooler: không dùng câu lệnh chuẩn bị sẵn, không giữ sẵn kết nối, tự nối lại khi bị ngắt. Đã thử qua PgBouncer.
- [ ] Đặt `DATABASE_URL` là **địa chỉ có `-pooler`**, `DB_POOL_MAX=2`; xem lần mở đầu sau khi Neon ngủ.
- [ ] Dùng tài khoản database riêng cho ứng dụng, chỉ có quyền cần thiết.
- [ ] Sao lưu trước buổi demo, thử khôi phục một lần.

### 5.4 Backend trên Vercel

- [x] Tạo dự án với Root Directory là `backend`; điểm vào `app/main.py` được Vercel tự nhận.
- [x] `backend/vercel.json`: vùng `sin1`, tối đa 60 giây, bỏ `tests/`.
- [x] **Tệp dữ liệu:** `python -m pipelines.publish_data` gom và nén tệp; backend tự tải về `/tmp/data` khi cần (`core/datafiles.py`).
- [x] Tạo kho Vercel Blob riêng tư và tải gói lên (27/12/2026, 12 tệp, 33 MB). Dùng gói tạo bằng `--cong-khai` (không danh bạ, không giá thuê, giá bán). Vượt 10 GB truyền tải mỗi tháng thì kho bị khóa 30 ngày.
- [x] Tác vụ đồng bộ chạy nền tự tắt trên Vercel.
- [x] Thiếu tệp hoặc kho không trả lời thì báo rõ, không làm sập ứng dụng; tệp tải về được đối chiếu mã SHA-256.
- [x] Font PDF DejaVu Sans kèm giấy phép nằm trong `backend/app/assets/`.
- [x] Hạ `limit` tối đa của `/roads` còn 8.000. `/regions` 3,1 MB nên giữ nguyên.
- [x] **Khóa nội bộ** `INTERNAL_API_KEY`: backend từ chối yêu cầu thiếu khóa và ẩn `/docs`, `/openapi.json`. Trên Vercel mà quên đặt khóa thì từ chối tất cả.
- [ ] Giới hạn đăng nhập và lượt dùng đã lưu trong database. Phần lượt gọi WeMap thì chưa: bộ nhớ của từng phiên bản chạy không dùng chung (`wemap_budget.py` đang đếm trong bộ nhớ).

### 5.5 Frontend trên Vercel

- [x] Tạo dự án với Root Directory là `frontend`, vùng `sin1`; CSS và JS ở `/static` tải được: https://vietmarketmap.vercel.app.
- [ ] `BACKEND_URL` trỏ tới địa chỉ production của backend, `BACKEND_TIMEOUT=55`. `BackendClient` đã gửi khóa nội bộ.
- [x] CDN giữ một ngày các dữ liệu dùng chung (`PUBLIC_DATA` trong `routes.py`). Trang có đăng nhập, dự án, đơn hàng và câu trả lời "chưa có dữ liệu" không được lưu đệm (có test).
- [ ] Kiểm tra cookie phiên có `Secure` và đăng nhập được trên HTTPS. Địa chỉ người dùng tự lấy từ `x-real-ip` khi chạy trên Vercel.

### 5.6 Biến môi trường và bảo mật

Nhập trong phần cài đặt của từng dự án Vercel, không ghi vào Git hay `vercel.json`.

| Dự án | Biến |
| --- | --- |
| Backend | `DATABASE_URL`, `DB_POOL_MAX`, `INTERNAL_API_KEY`, `DATA_STORE_URL`, `BLOB_READ_WRITE_TOKEN` |
| Frontend | `BACKEND_URL`, `BACKEND_TIMEOUT`, `INTERNAL_API_KEY`, `WEMAP_ACCESS_TOKEN`, `CONTACT_EMAIL` |
| Khi có thanh toán | `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET`, `PUBLIC_URL` (đặt ở backend) |

- [ ] Bản xem thử (Preview) dùng database riêng, ví dụ một nhánh Neon; không ghi vào dữ liệu demo.
- [ ] Giới hạn token WeMap theo tên miền production. Bản Preview có tên miền khác nên có thể chỉ hiện bản đồ nội bộ.
- [ ] Địa chỉ trả về và IPN của VNPay dùng tên miền production, vì bản Preview mặc định bị Vercel chặn bằng đăng nhập.
- [ ] Rà danh bạ công ty trước khi công khai: quyền dùng nguồn và thông tin cá nhân. Chưa chắc thì tắt lớp này và không chép bảng đó lên Neon.

### 5.7 Kiểm tra sau khi triển khai

- [x] Mã Vercel đã vào `main`, CI đạt (PR #13). Từ nay chỉ gộp vào `main` khi CI đạt, vì `main` là nhánh triển khai production.
- [ ] `/health` của backend báo tốt khi có khóa; gọi thẳng API không có khóa thì bị từ chối.
- [ ] Mở link bằng cửa sổ ẩn danh, trên 4G và trên điện thoại; bản đồ WeMap hiện đủ nền, không lỗi 401/403.
- [ ] Đi hết kịch bản mục 10: hồ sơ, xếp hạng, gợi ý, vùng phục vụ, chỉ đường, PDF và Excel.
- [ ] Đo lần mở đầu sau khi để yên hơn 5 phút và lần mở tiếp theo; ghi vào báo cáo.
- [ ] Xem log Vercel: không có lỗi 500, không lộ token hay mật khẩu.
- [ ] Theo dõi hạn mức Vercel và Neon; vượt hạn mức có thể bị tạm dừng đúng ngày demo.
- [ ] Thử quay về bản triển khai trước. Trước buổi bảo vệ 10 phút, mở sẵn trang để đánh thức hệ thống.

**Nguồn:** [giới hạn Vercel Functions](https://vercel.com/docs/functions/limitations), [FastAPI trên Vercel](https://vercel.com/docs/frameworks/backend/fastapi), [quyền Git trên Vercel](https://vercel.com/docs/git), [gói Neon](https://neon.com/docs/introduction/plans), [kết nối qua pooler của Neon](https://neon.com/docs/connect/connection-pooling).

**Xong khi:** người ngoài nhóm mở link bằng điện thoại và tự đi hết kịch bản ở mục 10.

## 6. Giao diện và phân tích

### 6.1 P0: Phần đã cam kết trong báo cáo

Lấy từ `PLAN.md` và [mapping-bao-cao.md](reports/mapping-bao-cao.md). Mục có ⭐ là bắt buộc nghiệm thu theo `PLAN.md`. Bỏ mục nào thì ghi lý do vào phần hạn chế của báo cáo.

- [x] ⭐ **Tìm theo tiêu chí:** lưới Cầu Giấy lọc theo số quán tối đa và khoảng cách tới trường; danh sách phường lọc theo số quán. Không có kết quả thì báo rõ.
- [x] ⭐ **Lưới 250 m của Cầu Giấy:** có trên bản đồ chính (lớp WeMap SDK và bản đồ nội bộ) và trong Studio: điểm số, tô màu, lọc, thẻ chi tiết từng ô, đặt cửa hàng A vào ô. Máy thiếu `coffee.json` thì chạy `docker compose exec backend python -m pipelines.coffee_grid`.
- [x] Xem lại lớp lưới trên **nền WeMap trực tuyến** với token thật (27/12/2026): lưới, thẻ ô, đổi nền đều chạy; đã sửa lỗi thẻ tìm địa chỉ WeMap che thẻ ô.
- [ ] Chụp ảnh lớp lưới trên nền WeMap trực tuyến cho báo cáo.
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
- [ ] Trang giới thiệu: sản phẩm cho ai, làm được gì, nút dùng thử, bảng giá.
- [ ] Hướng dẫn nhanh lần đầu theo luồng: chọn ngành → xem khu vực → so sánh → xác minh.
- [x] Tab Hồ sơ lúc chưa chọn phường: có hướng dẫn và nút mở phường thí điểm Cầu Giấy.
- [x] Sửa nhãn dân số còn hiện chữ thô "reference" thành "Tham chiếu".
- [ ] Vẽ vòng 400/800 m quanh điểm A (API `locations/analyze` đã có).
- [ ] Hiện khoảng trống thị trường trên bản đồ (API `market/gaps` đã có).
- [ ] Bấm điểm hút khách gần nhất để chỉ đường: lưới Cầu Giấy đã liệt kê 3 điểm, chưa bấm được.
- [ ] Nút quay về cấp hành chính cao hơn.
- [x] Chú giải ghi năm dân số và ngày chụp dữ liệu điểm. Riêng lưới 250 m chưa ghi vì tệp lưới không lưu ngày chụp.
- [ ] Bản đồ toàn quốc: mới có dân số của 1/34 tỉnh. Nạp dân số 33 tỉnh còn lại từ nguồn chính thức, hoặc ẩn chỉ số này ở cấp tỉnh.
- [ ] Kiểm tra trên điện thoại và máy tính bảng thật, Safari và Firefox; đã xem ở khổ 1440, 1280, 768, 390px trên Chrome.
- [ ] Khả năng tiếp cận: đi hết luồng chính chỉ bằng bàn phím và thử trình đọc màn hình.
- [ ] Trang 404 và 500 bằng tiếng Việt; trạng thái đang tải và lỗi nhất quán.
- [x] PDF có bản đồ: báo cáo cà phê vẽ toàn lưới Cầu Giấy và đánh dấu ô đang chọn. Báo cáo chung của Studio vẫn chỉ có bảng.

## 7. P1: Mô hình và dữ liệu

### 7.1 Làm cho điểm số thuyết phục

Với trọng số mặc định, 126 xã/phường chia thành: 5 nơi nên khảo sát tiếp, 66 nơi điểm dưới 60, 55 nơi chưa đủ dữ liệu. Cầu Giấy hạng 11/71 với 55,7 điểm, thuộc nhóm dưới 60.

- [x] Xem lại ngưỡng và cách gọi tên nhãn. Giữ mốc 60; đổi "Không đề xuất" thành "Điểm dưới ngưỡng 60", mỗi nơi có một dòng lý do.
  - Mốc 60 do nhóm tự đặt để rút gọn danh sách, chưa được kiểm định; giao diện ghi rõ điều này.
  - Số nơi đạt mốc: 55 điểm có 11 nơi, 60 điểm có 5 nơi, 65 điểm có 3 nơi. Không hạ mốc để Cầu Giấy lọt vào danh sách.
- [x] Chỉ tiêu nhu cầu trực tiếp: ẩn thanh trọng số khi không địa bàn nào có số liệu, kèm dòng giải thích. Tỷ trọng thật là 40/33/27% và hiện trên màn hình.
- [x] Tách "điểm thấp" với "chưa đủ dữ liệu để kết luận". Cả 55 nơi chưa đủ dữ liệu là do OSM chưa ghi quán cà phê nào.
- [ ] Đưa ba điểm trên vào báo cáo, nhất là việc Cầu Giấy được chọn thí điểm nhưng không vượt mốc.
- [x] Phân tích độ nhạy: đổi từng trọng số ±20%, 7 kịch bản; Hà Đông, Nghĩa Đô, Bạch Mai, Tương Mai luôn ở nhóm 5 đầu. Khác `PLAN.md` (±10 điểm phần trăm, top 10) nên cần sửa kế hoạch theo mã.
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
- [ ] Đưa bảng và phần giải thích vào báo cáo, slide; cũng không dùng chữ "dự báo" ở đó.

### 7.3 Xác minh thực địa

- [ ] Phường Cầu Giấy đang có 0/356 điểm được xác minh. Nhóm không đi thực địa: đã thay bằng [đối chiếu trực tuyến](doi-chieu-truc-tuyen.md) (20/49 quán OSM có tên ở Cầu Giấy có nguồn thứ hai).
- [ ] Chụp ảnh mặt tiền, ghi ngày; tránh chụp rõ mặt người.
- [ ] Tính tỷ lệ OSM đúng, sai, thiếu và ghi vào báo cáo.
- [ ] Duyệt thêm địa chỉ công ty: đã duyệt 51 trên 10.329 hồ sơ có mốc.

### 7.4 Thử với người dùng

- [ ] Mời khoảng 5 người ngoài nhóm, ưu tiên người đang bán hoặc định mở quán.
- [ ] Giao 3 nhiệm vụ: tìm phường, chọn một vị trí, giải thích vì sao vị trí đó được gợi ý. Người hướng dẫn không nhắc.
- [ ] Ghi số người làm được, thời gian, chỗ vướng; sửa lỗi nặng nhất rồi nêu trước và sau trong báo cáo.

### 7.5 Nguồn và giấy phép

- [ ] Bổ sung `docs/data-sources.md`: đã có OSM, Overture Maps, dân số tỉnh; còn thiếu hai gói thị trường của nhóm, Q&Me, Foody.
- [ ] Phần lớn hồ sơ công ty thiếu ngành (17.312/19.007 lúc rà 25/12): đếm lại, bổ sung được bao nhiêu thì ghi rõ, còn lại hiện "chưa rõ".
- [ ] Ghi công WeMap và OpenStreetMap ở mọi bản đồ, PDF, Excel.

## 8. P1: Chất lượng kỹ thuật

- [ ] **Cả nhóm dùng chung gói `VietMarket-Hanoi-10329`** (không có trên Git), cách nạp ở [market-expansion.md](market-expansion.md#dùng-gói-vietmarket-hanoi-10329-của-nhóm). Không có gói thì dựng lại từ dữ liệu mở theo [market-expansion.md](market-expansion.md#dựng-từ-dữ-liệu-mở-khi-không-có-gói-của-nhóm); bản dựng lại không có giá thuê, giá bán.
- [x] CI chạy xanh trên GitHub (commit `b2f0b06`).
- [x] Sửa đường dẫn huy hiệu CI ở đầu README.
- [ ] Bảo vệ nhánh `main`: cần CI xanh và một người duyệt.
- [ ] Giảm thời gian tải địa giới: đã nén gzip và cho trình duyệt nhớ 120 giây; còn thiếu đơn giản hóa ranh giới theo mức thu phóng (3 MB trước khi nén).
- [ ] Đo và ghi thời gian phản hồi của hồ sơ, tìm kiếm, phân tích vị trí.
- [ ] Tiêu đề bảo mật cho frontend: CSP, chống nhúng khung, chống đoán kiểu nội dung.
- [ ] Test trình duyệt cho bản đồ WeMap với style giả: Marker, đổi nền không mất lớp, vẽ vùng.
- [ ] Test trên máy đọc phải token thật trong `.env` khi biến môi trường để trống, làm sai vài test. Sửa để test luôn tách khỏi `.env`.
- [ ] `mypy` trong Docker trên Windows báo "Bus error": đã có cách tránh (`--cache-dir=/tmp/mypy`), nên đặt sẵn trong cấu hình.
- [ ] Chạy thử README và [submission.md](submission.md) trên một máy sạch; mỗi thành viên tự chạy được một lần. README còn ghi lưới 250 m và xuất PDF là việc tương lai, cần sửa.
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
- [ ] Đánh dấu lại `PLAN.md`: còn 129 mục mở, một số đã làm mà chưa tích.
- [ ] Mục hạn chế và hướng phát triển viết thẳng thắn.

### 9.2 Tài liệu và trình bày

- [ ] Thêm ảnh từng bước vào [user-guide.md](user-guide.md); phần chữ và bảng xử lý lỗi đã có.
- [ ] Slide: vấn đề → khách hàng → demo → WeMap → mô hình điểm và kiểm chứng → mô hình kinh doanh → hạn chế.
- [ ] Video 3–5 phút, dùng làm phương án dự phòng khi mất mạng.
- [ ] Mỗi người trình bày được phần mình làm và hiểu tổng thể.

### 9.3 Đóng góp của từng người

Một tài khoản đang có 251/270 commit (tính cả commit gộp).

- [ ] Ghi bảng đóng góp thật, gồm cả việc ngoài mã: thực địa, tổng hợp nguồn, báo cáo, thiết kế.
- [ ] Từ nay mỗi người commit phần mình làm bằng tài khoản của mình, qua PR.
- [ ] Không sửa lịch sử Git để làm đẹp số liệu.

## 10. Kịch bản demo đề xuất

Kể theo một nhân vật: *một bạn trẻ muốn mở quán cà phê mang đi ở Cầu Giấy*.

1. Vào trang giới thiệu, đăng ký tài khoản miễn phí.
2. Xem bản đồ Hà Nội, tìm "cau giay" không dấu, mở hồ sơ phường.
3. Mở Studio, tab Nhu cầu và giá: khách ở đây cần gì, muốn gì; lọc lưới 250 m tối đa 3 quán, trường trong 400 m.
4. Bấm tính năng Pro, được mời nâng cấp, thanh toán bằng VNPay sandbox.
5. Nhận gợi ý địa điểm, mở "Vì sao?".
6. Chọn một điểm, xem vùng phục vụ 5/10/15 phút.
7. Chỉ đường bằng WeMap.
8. So sánh hai vị trí, đổi trọng số để thấy hạng thay đổi.
9. Lưu dự án, xuất PDF, đăng xuất rồi đăng nhập để mở lại.
10. Nói rõ hạn chế và việc cần kiểm tra tại chỗ.

Trang giới thiệu ở bước 1 chưa làm; bước 4 cần khóa VNPay trong `.env`. [user-guide.md](user-guide.md) có một kịch bản khác, dài hơn và thiên về dữ liệu: chọn một kịch bản chính trước khi tập.

## 11. Câu hỏi nên chuẩn bị

| Câu hỏi | Cần có để trả lời |
| --- | --- |
| Hệ thống này là thương mại điện tử ở chỗ nào? | Luồng gói dịch vụ, thanh toán (mục 3) |
| Ai trả tiền, vì sao không dùng Google Maps? | [business-model.md](business-model.md) mục 4 và 5 |
| Mô hình thua cả cách xếp theo dân số, vậy dùng để làm gì? | Bỏ điểm trừ cạnh tranh thì mô hình ngang cách xếp theo dân số (7.2). Nhóm giữ điểm trừ vì người mới mở quán cần tránh nơi đã nhiều quán. Thêm độ ổn định ở 7.1 |
| Khách hàng cần gì, sao không khảo sát? | Bảng nhu cầu – mong muốn có nguồn (mục 4), kèm giới hạn của nguồn thứ cấp |
| Dữ liệu lấy ở đâu, có được phép dùng không? | Bảng nguồn và giấy phép (7.5) |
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

1. **Song song ngay:** chốt quyết định (mục 2), chốt giá gói, duyệt nội dung chính sách, liên hệ WeMap, đăng ký VNPay sandbox. Các việc này phụ thuộc người khác hoặc cần thời gian chờ.
2. **Mã:** mục 6.1.
3. **Triển khai sớm một bản thử lên Vercel** (mục 5.2), không đợi đến cuối.
4. **Giải thích kết quả kiểm chứng, thử với người dùng,** rồi mục 6.2.
5. **Đóng băng tính năng,** rồi mới chụp ảnh, quay video, làm slide.
6. **Tập demo** trên link trực tuyến, có video dự phòng.

**Nếu thiếu thời gian,** cắt theo thứ tự: mục 12, rồi mục 6.2, rồi các việc không có ⭐ ở mục 6.1. Lưới 250 m là việc ⭐: chỉ cắt khi cả nhóm đồng ý và ghi lý do vào báo cáo. Giữ lại tài khoản, thanh toán, phần nhu cầu khách hàng, triển khai và hồ sơ nộp.

## 14. Kiểm tra lần cuối trước khi nộp

- [ ] Link trực tuyến mở được trên máy lạ và điện thoại.
- [ ] Luồng đăng ký → thanh toán → dùng Pro → lưu → xuất PDF chạy trọn.
- [ ] Trang điều khoản, bảo mật, hoàn tiền mở được từ chân trang trên link trực tuyến.
- [ ] Không còn dữ liệu demo hoặc số liệu không có nguồn.
- [ ] Không có token, mật khẩu, dữ liệu danh bạ nội bộ trong Git, ảnh, slide, video.
- [ ] CI xanh, README đúng, bảng nghiệm thu đủ.
- [ ] Số liệu trong slide, báo cáo và hệ thống khớp nhau.
