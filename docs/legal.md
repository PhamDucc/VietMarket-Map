# Đối chiếu pháp luật

Tra ngày 27/12/2026, dùng cho mục 3.6 của [viec-can-lam.md](viec-can-lam.md) và phần pháp lý trong báo cáo. Đây là bản tự đối chiếu của nhóm sinh viên, **không phải ý kiến pháp lý**.

Hệ thống là đồ án, chỉ thanh toán thử qua VNPay sandbox và không thu tiền thật. Nhóm chưa xác định được các luật dưới đây áp dụng tới đâu cho một đồ án như vậy, nên lấy yêu cầu của luật làm chuẩn thiết kế và ghi rõ chỗ chưa đạt.

## Văn bản đang có hiệu lực

| Văn bản | Hiệu lực | Ghi chú |
| --- | --- | --- |
| Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 | 01/01/2026 | |
| Nghị định 356/2025/NĐ-CP | 01/01/2026 | Hướng dẫn luật trên, thay Nghị định 13/2023/NĐ-CP |
| Luật Thương mại điện tử số 122/2025/QH15 | 01/7/2026 | |
| Nghị định 248/2026/NĐ-CP | 01/7/2026 | Hướng dẫn luật trên. Nghị định 52/2013/NĐ-CP và 85/2021/NĐ-CP hết hiệu lực từ ngày này, trừ phần chuyển tiếp ở Điều 53 |
| Luật Bảo vệ quyền lợi người tiêu dùng số 19/2023/QH15 | 01/7/2024 | Bản hợp nhất 180/2026/VBHN-LQ-VPQH. Luật 27/2026/QH16 sửa một số khoản **từ 01/7/2027**, chưa áp dụng |

Báo cáo không nên dẫn Nghị định 13/2023, 52/2013 hay 85/2021 như văn bản đang áp dụng.

## Hệ thống đáp ứng tới đâu

✅ đã có · 🟡 một phần · ❌ chưa có

| Yêu cầu | Căn cứ | Mức | Hiện trạng |
| --- | --- | --- | --- |
| Đồng ý tự nguyện, rõ ràng, theo từng mục đích; im lặng không phải đồng ý | Luật 91/2025, Điều 9; NĐ 356, Điều 6 khoản 3 | ✅ | Hai ô riêng cho điều khoản và dữ liệu, không chọn sẵn |
| Lưu được ai đồng ý, lúc nào, với nội dung gì | NĐ 356, Điều 6 khoản 1, 2 | ✅ | `users.consent_at`, `users.policy_version` (migration 0016). Tài khoản tạo trước đó để trống phiên bản |
| Công khai mục đích, phạm vi, thời hạn lưu, biện pháp bảo vệ trước khi thu thập | Luật 19/2023, Điều 16, 17; NĐ 248, Điều 5 | ✅ | Trang `/privacy`, có đường dẫn ngay ở ô đồng ý |
| Quyền xem, sửa, xóa dữ liệu, rút đồng ý | Luật 91/2025, Điều 4, 10, 14; Luật 19/2023, Điều 20 | 🟡 | Tự xem và tự xóa tài khoản được. Chưa tự sửa email, chưa tải được bản sao dữ liệu |
| Thời hạn xử lý yêu cầu: phản hồi 2 ngày làm việc; rút đồng ý 15 ngày, sửa hoặc cung cấp 10 ngày, xóa 20 ngày | NĐ 356, Điều 5 | 🟡 | Đã cam kết trong `/privacy`; nhóm phải có người trực kênh liên hệ |
| Xóa dữ liệu khi hết thời hạn lưu | Luật 19/2023, Điều 20 khoản 3 | 🟡 | Lần thử đăng nhập và phiên hết hạn chỉ bị xóa khi có lần thử sau; nhật ký trên Vercel giữ 1 giờ; Neon giữ lịch sử khôi phục tối đa 6 giờ |
| Hồ sơ đánh giá tác động xử lý dữ liệu; chuyển dữ liệu ra nước ngoài | Luật 91/2025, Điều 20, 21, 38 | ❌ | Chưa lập. Luật có miễn, hoãn cho đơn vị nhỏ, chưa xác định đồ án có thuộc diện không. Trang đã chạy trên Vercel và Neon ở Singapore, tức là có chuyển dữ liệu ra nước ngoài: đã công khai trong `/privacy`, **nhóm còn phải xem có phải lập hồ sơ không** |
| Công khai điều khoản, giá, thanh toán, hoàn tiền, kênh khiếu nại ở chỗ dễ thấy, bằng tiếng Việt | Luật 122/2025, Điều 11; NĐ 248, Điều 7, 10, 16, 17 | ✅ | Ba trang chính sách, chân trang ở mọi trang kể cả trang bản đồ |
| Công khai tên, địa chỉ, người đại diện hoặc mã số thuế của chủ nền tảng | NĐ 248, Điều 4; Luật 19/2023, Điều 37 | ❌ | Chỉ ghi tên nhóm và môn học. Phải bổ sung nếu bán thật |
| Có cơ chế đồng ý điều khoản trước khi mở tài khoản | Luật 122/2025, Điều 11 khoản 4 | ✅ | Trang `/register`, kiểm tra ở cả frontend và backend |
| Trước khi đặt: hiện dịch vụ, giá chi tiết, cách thanh toán, cho xem lại và đồng ý | Luật 122/2025, Điều 12 khoản 1, 2 | ✅ | Trang `/checkout` |
| Sau khi đặt: xem lại đơn trong tài khoản | Luật 122/2025, Điều 12 khoản 3 | ✅ | `/orders/{mã đơn}`, danh sách đơn trong `/account` |
| Lưu dữ liệu hợp đồng tối thiểu 3 năm (1 năm với đơn vị nhỏ) | Luật 122/2025, Điều 16 khoản 2 | ❌ | Xóa tài khoản là xóa luôn đơn, chấp nhận được với đơn thử. Bán thật thì phải giữ đơn và ẩn danh người mua |
| Thông báo nền tảng với cơ quan nhà nước trước khi hoạt động | Luật 122/2025, Điều 14 | ❌ | Chưa làm, cần làm trước khi bán thật |
| Người mua được chấm dứt hợp đồng trong 30 ngày và nhận lại phần chưa dùng trong 30 ngày nếu thông tin sai hoặc thiếu | Luật 19/2023, Điều 38 khoản 3, 4 | ✅ | Ghi trong `/refund`. Hiện chưa thu tiền nên chưa có quy trình hoàn |
| Không tự gia hạn khi chưa cho người mua lựa chọn | Luật 19/2023, Điều 25 khoản 13 | ✅ | Gói tự hết hạn, không trừ tiền kỳ sau |

Quy định về dịch vụ liên tục (Luật 19/2023, Điều 41, 42) áp dụng cho dịch vụ từ 3 tháng trở lên hoặc không xác định thời hạn (Điều 3 khoản 6). Gói 30 ngày không tự gia hạn không thuộc trường hợp này; bán gói quý hoặc năm thì phải xem lại.

## Mức chắc chắn của phần tra cứu

- **Luật 19/2023:** đọc nguyên văn các điều đã dẫn trong [bản hợp nhất trên cổng Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/180-vbhn-vpqh.signed.pdf).
- **Các văn bản còn lại:** đọc ở trang chép lại, không phải Công báo. Gồm [Luật 91/2025](https://ketoananpha.vn/luat-bao-ve-du-lieu-ca-nhan-nam-2025), [Nghị định 356/2025](https://hethongphapluat.com/nghi-dinh-356-2025-nd-cp-huong-dan-luat-bao-ve-du-lieu-ca-nhan.html), [Luật 122/2025](https://hethongphapluat.com/luat-thuong-mai-dien-tu-2025.html), [Nghị định 248/2026](https://hethongphapluat.com/nghi-dinh-248-2026-nd-cp-huong-dan-luat-thuong-mai-dien-tu.html), [Điều 52, 53 của Nghị định 248](https://ketoanbaoloc.com/van-ban-phap-luat/nd-248-2026-nd-cp).
- **Mới thấy qua bản tóm tắt, chưa đọc nguyên văn:** Luật 91/2025, Điều 38 (miễn, hoãn cho đơn vị nhỏ) và điều khoản thay thế Nghị định 13/2023 trong Nghị định 356.
- Trước khi nộp, đối chiếu số điều với [Công báo](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-248-2026-nd-cp-469983.htm) hoặc trang văn bản của Chính phủ.
