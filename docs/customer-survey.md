# Phụ lục tùy chọn cho dữ liệu phản hồi cũ

Bản Hà Nội dùng [nghiên cứu thứ cấp](research-hanoi.md). Không thu phiếu và không cần CSV khảo sát. Tài liệu dưới đây chỉ dùng khi có sẵn phản hồi hợp lệ từ một đợt khác.

Tài liệu này mô tả bảng hỏi 11 câu, bảng mã hóa chuẩn (codebook) và hợp đồng CSV ẩn danh dùng cho module thuần Python [customer_insights.py](../backend/app/services/customer_insights.py).

> **Nguyên tắc trung thực dữ liệu:** tuyệt đối **không bịa phiếu thật**. Mọi ví dụ CSV trong tài liệu này và dữ liệu trong `backend/tests/unit/test_customer_insights.py` đều là dữ liệu **minh họa tổng hợp** (`SYN-*`), chỉ dùng để kiểm thử cấu trúc và logic. Chỉ đưa vào báo cáo những số liệu tính từ phiếu khảo sát thật đã thu thập.

## 1. Mục tiêu và phạm vi

- **Ngành hàng thí điểm:** đồ uống mang đi.
- **Địa bàn:** cụm khảo sát tại Cầu Giấy, Hà Nội. Những tên cụm bên dưới chỉ minh họa mã hóa, có thể trải sang địa bàn lân cận. Đối chiếu vị trí với ranh phường 00166 khi chọn hai cụm thực địa.
- **Đối tượng mục tiêu:** khách hàng từ **18 đến 35 tuổi** (`MIN_AGE = 18`, `MAX_AGE = 35`).
- **Mục đích phân tích:** đo tần suất mua, khung giờ cao điểm, mức giá thường trả và giá tối đa sẵn sàng trả, thời gian chờ, nhu cầu chưa đáp ứng và mong muốn theo từng cụm Cầu Giấy và từng phân khúc khách hàng.

## 2. Nguyên tắc ẩn danh và quyền riêng tư

1. **Câu 1 là đồng ý tham gia bắt buộc:** phiếu thiếu đồng ý hoặc từ chối sẽ bị loại (`missing_consent`).
2. **Không thu thập dữ liệu định danh cá nhân (PII):** không đưa họ tên, email, số điện thoại, địa chỉ nhà, CCCD hay tài khoản mạng xã hội vào file CSV.
3. **Chỉ đọc danh sách cột cho phép (`ALLOWED_COLUMNS`):** `summarize()` bỏ qua mọi cột ngoài 12 cột hợp đồng.
4. **Lọc chuỗi nghi ngờ PII trong trường văn bản/tag:** token chứa `@`, từ 9 chữ số liên tiếp trở lên (kể cả ngăn cách bởi dấu cách/gạch ngang/dấu chấm), hoặc dài hơn 60 ký tự sẽ bị loại bỏ.
5. **Chỉ trả số liệu tổng hợp:** đầu ra không bao giờ chứa `response_id`, dòng thô hay giá trị cá nhân.

## 3. Bảng hỏi 11 câu (Q1–Q11)

Bảng hỏi tách rõ **hành vi hiện tại**, **nhu cầu chưa đáp ứng** và **mong muốn**.

| Câu | Cột CSV | Nhóm thông tin | Nội dung hỏi | Kiểu trả lời |
| --- | --- | --- | --- | --- |
| Q1 | `consent` | Điều kiện | Bạn đồng ý tham gia khảo sát ẩn danh này không? | Có / Không (bắt buộc) |
| Q2 | `age` | Điều kiện | Độ tuổi hiện tại của bạn (năm)? | Số nguyên (lọc 18–35) |
| Q3 | `segment` | Phân khúc | Bạn thuộc nhóm nào? | Một lựa chọn: sinh viên / người đi làm / khác |
| Q4 | `cluster` | Không gian | Cụm khu vực bạn thường mua đồ uống mang đi tại Cầu Giấy? | Mã cụm (hoặc tên cụm) |
| Q5 | `frequency_per_week` | Hành vi | Trung bình bạn mua đồ uống mang đi bao nhiêu lần mỗi tuần? | Số không âm (0–35) |
| Q6 | `peak_time_slot` | Hành vi | Bạn thường mua vào khung giờ nào? | Chọn nhiều, ngăn cách bằng `;` |
| Q7 | `usual_price_vnd` | Hành vi | Mức giá bạn thường trả cho 1 ly (VNĐ)? | Số dương (≤ 1.000.000) |
| Q8 | `max_price_vnd` | Hành vi / WTP | Mức giá tối đa bạn sẵn sàng trả cho 1 ly (VNĐ)? | Số dương (≤ 1.000.000) |
| Q9 | `wait_time_min` | Hành vi | Thời gian chờ thực tế/chấp nhận được khi mua mang đi (phút)? | Số không âm (0–120) |
| Q10 | `unmet_needs` | Nhu cầu chưa đáp ứng | Điều gì khiến bạn chưa hài lòng ở các quán hiện tại? | Chọn nhiều, ngăn cách bằng `;` |
| Q11 | `wants` | Mong muốn | Yếu tố nào bạn mong muốn nhất ở quán đồ uống mang đi? | Chọn nhiều, ngăn cách bằng `;` |

## 4. Bảng mã hóa chuẩn (Codebook)

### 4.1. Cụm khu vực Cầu Giấy (`cluster`)

| Mã chuẩn | Nhãn hiển thị | Bí danh tự động nhận diện (không phân biệt dấu) |
| --- | --- | --- |
| `xuan_thuy_dai_hoc` | Xuân Thủy – ĐH Quốc gia / ĐH Sư phạm | `xuan_thuy`, `dai_hoc_quoc_gia`, `dhqg`, `dhsp` |
| `duy_tan_van_phong` | Duy Tân – Trần Thái Tông | `duy_tan`, `tran_thai_tong` |
| `cau_giay_trung_tam` | Trục Cầu Giấy – Công viên Cầu Giấy | `cau_giay`, `cong_vien_cau_giay` |
| `trung_kinh_yen_hoa` | Trung Kính – Yên Hòa / Vũ Phạm Hàm | `trung_kinh`, `yen_hoa`, `vu_pham_ham` |
| `hoang_quoc_viet` | Hoàng Quốc Việt – Nghĩa Tân | `nghia_tan` |
| `chua_ha_tran_dang_ninh` | Chùa Hà – Trần Đăng Ninh – Nguyễn Khánh Toàn | `chua_ha`, `tran_dang_ninh`, `nguyen_khanh_toan` |

### 4.2. Phân khúc (`segment`)

| Mã chuẩn | Nhãn hiển thị | Bí danh nhận diện |
| --- | --- | --- |
| `student` | Sinh viên | `sinh vien`, `sinh_vien`, `sv` |
| `office_worker` | Người đi làm / văn phòng | `di lam`, `nguoi di lam`, `van phong`, `nhan vien`, `nhan vien van phong`, `office` |
| `other` | Khác | `khac`, hoặc các giá trị không trống khác (tránh rò rỉ văn bản tự do) |

### 4.3. Khung giờ (`peak_time_slot`)

| Mã chuẩn | Ý nghĩa | Bí danh nhận diện |
| --- | --- | --- |
| `morning` | Sáng (07:00–10:00) | `sang`, `buoi_sang`, `07_10` |
| `noon` | Trưa (11:00–13:00) | `trua`, `buoi_trua`, `lunch`, `11_13` |
| `afternoon` | Chiều (13:00–17:00) | `chieu`, `buoi_chieu`, `13_17` |
| `evening` | Tối (17:00–22:00) | `toi`, `buoi_toi`, `night`, `17_22` |

### 4.4. Nhu cầu chưa đáp ứng (`unmet_needs`) & mong muốn (`wants`)

Chỉ tổng hợp các mã có trong bảng và bí danh tương ứng. Bỏ qua văn bản tự do và mã cụm ngoài danh mục.

| Nhóm | Mã chuẩn gợi ý | Bí danh tiếng Việt |
| --- | --- | --- |
| `unmet_needs` | `long_wait` | `chờ lâu`, `xếp hàng lâu` |
| `unmet_needs` | `high_price` | `giá cao`, `đắt` |
| `unmet_needs` | `no_parking` | `không có chỗ dừng`, `khó dừng xe` |
| `unmet_needs` | `low_sugar_options` | `ít lựa chọn ít đường`, `thiếu lựa chọn ít đường` |
| `wants` | `fast_service` | `giao nhanh`, `phục vụ nhanh` |
| `wants` | `combo_discount` | `ưu đãi combo`, `combo rẻ` |
| `wants` | `consistent_quality` | `chất lượng ổn định` |
| `wants` | `early_opening` | `mở cửa sớm` |
| `wants` | `mobile_preorder` | `đặt trước online` |
| `wants` | `near_route` | `gần trường văn phòng`, `tiện đường` |

## 5. Hợp đồng CSV

- **Mã hóa tệp:** UTF-8 (hỗ trợ cả UTF-8 có BOM từ Excel).
- **Ký tự phân tách cột:** `,` (dấu phẩy); header 12 cột không phân biệt hoa/thường.
- **Ký tự phân tách câu chọn nhiều:** `;` hoặc `|`. Các mã trùng lặp trong cùng một phiếu chỉ được đếm **1 lần**.
- **Định dạng số:**
  - `age`: số nguyên thuần túy (`18`..`35`).
  - `frequency_per_week`, `wait_time_min`: hỗ trợ dấu `.` hoặc một dấu `,` thập phân.
  - `usual_price_vnd`, `max_price_vnd`: số dương VNĐ (chấp nhận cả dạng phân tách nghìn như `25.000` hoặc `25,000`).
- **Xử lý ô trống hoặc sai định dạng ở câu tùy chọn:** ô đó bị coi là không trả lời (`None` / rỗng) và **chỉ giảm cỡ mẫu `n` của đúng câu đó**, không làm mất dữ liệu hợp lệ ở các câu khác cùng phiếu.

### Ví dụ cấu trúc CSV (dữ liệu MINH HỌA, KHÔNG phải phiếu thật)

```csv
response_id,consent,age,segment,cluster,frequency_per_week,peak_time_slot,usual_price_vnd,max_price_vnd,wait_time_min,unmet_needs,wants
SYN-EXAMPLE-01,yes,21,student,xuan_thuy_dai_hoc,4,morning;afternoon,25000,35000,5,long_wait;no_parking,fast_service;combo_discount
SYN-EXAMPLE-02,yes,28,office_worker,duy_tan_van_phong,3,morning;noon,35000,50000,7,high_price,mobile_preorder;consistent_quality
```

## 6. Quy tắc làm sạch và cấu trúc đầu ra

`app.services.customer_insights.summarize(rows: list[dict[str, str]]) -> dict` lọc theo thứ tự:

1. **Loại trùng (`duplicate`):** theo `response_id` (không phân biệt hoa/thường); nếu `response_id` trống thì tạo dấu vân tay từ 11 cột dữ liệu còn lại.
2. **Loại thiếu đồng ý (`missing_consent`):** chấp nhận `yes`, `y`, `true`, `1`, `co`, `dong_y`, `dong y`, `agree` (không phân biệt dấu/hoa/thường).
3. **Loại sai tuổi (`invalid_age`):** chỉ nhận số nguyên trong đoạn `[18, 35]`.

Cấu trúc JSON trả về gồm:

- `sample`: `total_rows`, `valid_rows`, `excluded_rows`, `excluded_reasons` (`duplicate`, `missing_consent`, `invalid_age`).
- `age_range`: `{"min": 18, "max": 35}`.
- `overall`: tổng hợp toàn tập gồm `valid_rows`, `question_sample_sizes`, `segment_distribution`, `frequency` (trung bình, trung vị, số và tỷ lệ mua ≥ 3 lần/tuần, phân phối nhóm), `price_vnd` (`usual`, `max_willing`: `n`, `median`, `min`, `max`), `wait_time_min` (`n`, `mean`, `median`, `max`, `within_5_min_rate`), `peak_time_slots`, `unmet_needs`, `wants`.
- `by_cluster`: ánh xạ mã cụm Cầu Giấy → `label`, các chỉ số tổng hợp như trên và `by_segment` riêng cho cụm đó.
- `by_segment`: ánh xạ mã phân khúc → `label`, `share` và các chỉ số tổng hợp của phân khúc.

### Cách gọi nhanh bằng Python

```python
import csv
from pathlib import Path

from app.services.customer_insights import summarize

with Path("duong_dan_toi_file_khao_sat_that.csv").open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

summary = summarize(rows)
```

## Đọc dữ liệu khảo sát trong ứng dụng

Đặt CSV ẩn danh tại `data/private/survey.csv` ở gốc dự án. Gọi `GET /api/v1/survey/summary`. Khi thiếu tệp, trạng thái là `unavailable`. Khi dưới 5 phiếu hợp lệ, API chỉ trả cỡ mẫu và trạng thái `insufficient_sample`. API bỏ các nhóm dưới 5 phiếu khỏi bảng phân tích chi tiết. Đây là ngưỡng trình bày thử nghiệm. Không công bố dữ liệu nhạy cảm ngay cả với nhóm lớn hơn.

Mục tiêu khảo sát thử là 100 phiếu hợp lệ từ hai cụm, dự kiến chia đều sinh viên và nhân viên văn phòng. Ghi riêng cách tuyển mẫu, địa điểm đã xác nhận, ngày và khung giờ thu thập. Chỉ diễn giải kết quả trong mẫu đã hỏi. Chưa có căn cứ ngoại suy từ hai cụm ra 126 xã, phường.
