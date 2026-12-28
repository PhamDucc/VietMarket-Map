# Hướng dẫn sử dụng & kịch bản demo · VietMarket Map Hà Nội

Tài liệu hướng dẫn thao tác trực tiếp trên bản cài Hà Nội (địa giới 126 xã, phường VN-2025), sử dụng chế độ **bản đồ nội bộ** để trình bày và kiểm thử ổn định mà không tiêu hạn mức WeMap.

Kịch bản cho buổi bảo vệ, chạy trên trang thật: [kich-ban-demo.md](kich-ban-demo.md). Phần dưới dành cho bản chạy trên máy nội bộ.

---

## 1. Chuẩn bị nhanh trước khi demo

1. Đảm bảo đã nạp dữ liệu Hà Nội trong PostGIS và chép đủ các tệp bản chụp vào `data/processed/` theo gói bàn giao hiện hành (`market_expansion.sqlite`, `company_coverage.sqlite`, `outlets.sqlite`, `alley_audit.json` và tệp dữ liệu chuyên đề cà phê).
2. [Khởi chạy bản nộp](submission.md) tại `http://127.0.0.1:18080`. Bản phát triển dùng cổng 8080. Không đưa dữ liệu nội bộ, `.env` hay khóa API lên Git.
3. Khi demo không cần nền WeMap (hoặc chưa được cấp quyền Web SDK/Vector Tiles), luôn mở bằng tham số `map=offline` để dùng SDK với nền tại máy và không phát sinh yêu cầu WeMap. Giữ `companies=off` khi xem các lớp tổng hợp trong **Thị trường mở rộng** để tránh vẽ chồng lớp danh bạ gốc.

---

## 2. Kịch bản demo thực tế (từ Bản đồ điểm kinh doanh tới Studio Chuyên đề cà phê)

### Bước 1 · Mở lớp điểm kinh doanh gộp trên bản đồ nội bộ

- Truy cập: `/?map=offline&companies=off&layer=outlets`
- Quan sát khung bản đồ WeMap SDK nền nội bộ cùng bảng bên trái (**Thị trường mở rộng** đã mở sẵn ở lớp `Tất cả điểm kinh doanh`):
  - Quy mô toàn thành phố: **67.599 bản ghi** tại **61.452 cặp tọa độ phân biệt** (tổng hợp danh bạ có mốc, dịch vụ, bán lẻ và ăn uống; đã gom 690 dòng lặp hiển thị).
  - Con số trên mỗi vòng tròn là **số bản ghi trong cụm**. Bấm vào cụm (hoặc dùng nút `+`, `−`, `Toàn cảnh`) để phóng to; bấm vào từng điểm để xem bảng chi tiết nguồn, địa bàn, trạng thái xác minh và các cơ sở cùng tọa độ.
- **Lọc ngành và bật Bản đồ nhiệt:**
  - Chuyển bộ lọc lớp sang `Điểm gộp · Ăn uống` (`outlet_food`), `Điểm gộp · Bán lẻ và tiện ích` (`outlet_retail`) hoặc `Điểm gộp · Danh bạ và dịch vụ` (`outlet_business`).
  - Tích chọn **Bản đồ nhiệt** để quan sát vùng tập trung tương đối trong khung nhìn hiện tại. *Lưu ý:* so sánh ở cùng mức thu phóng; đây là chỉ báo trực quan theo cụm trong khung nhìn, chưa chuẩn hóa theo km².
- **Lọc theo nguồn và năm:** hai ô **Nguồn**, **Năm nguồn ghi nhận** chỉ liệt kê những gì lớp đang xem thật sự có, kèm số bản ghi; chọn một ô thì ô kia đếm lại theo. Ô bị khóa và ghi "Chỉ có: …" nghĩa là lớp đó chỉ có một nguồn hoặc một năm. Bản ghi gộp từ hai nguồn được tính ở cả hai.
- **Mở bảng so sánh và tra cứu sâu:** bấm nút **Tra cứu trong Phân tích** để chuyển sang `/studio#expansion` (giữ nguyên bộ lọc hiện tại).

### Bước 2 · So sánh, tra cứu trong `Studio → Thị trường mở rộng` (`/studio#expansion`)

1. **Điểm kinh doanh Hà Nội:**
   - Chọn nhóm ngành ở **So sánh theo ngành** (`Ăn uống`, `Bán lẻ và tiện ích`, `Danh bạ và dịch vụ`), mở mục **Áp lực cạnh tranh theo xã, phường** để xem bảng xếp hạng 126 địa bàn (hạng 1 là nhiều điểm quan sát nhất, đồng hạng khi bằng nhau, dấu `—` là chưa ghi nhận điểm).
   - Bấm tên một xã/phường trong bảng để mở nhanh lớp ngành đó trên bản đồ nội bộ.
2. **Độ phủ doanh nghiệp Hà Nội (`coverage` / `additional` / `consensus` / `refinement`):**
   - Xem tổng **8.634 hồ sơ** tại **4.345 vị trí** (gồm 8.081 mốc ban đầu và 553 mốc đề xuất bổ sung, trong đó có 55 mốc đồng thuận OSM + Overture; chỉ **51 hồ sơ** mang cờ đã duyệt).
   - Dùng các nút **Xem mốc mới**, **Đối chiếu mốc cũ** (180 đề xuất thay mốc cũ, tính riêng, không cộng vào tổng), **OSM và Overture**, **Xem chung** hoặc chọn từng xã/phường trong bảng **So sánh theo xã, phường**.
3. **Tra cứu và mở lại điểm trên bản đồ:**
   - Lọc theo lớp dữ liệu, xã/phường, đợt thu thập, điểm tin cậy hoặc từ khóa; bấm **Xem bản đồ** trên một dòng kết quả để mở `/?map=offline&companies=off` khoanh đúng điểm đó.
   - Mở mục **Kiểm tra dữ liệu** để xem thống kê các dòng đã tách riêng (`NEW_LAYER`, `ENRICHMENT`, `POSSIBLE_DUPLICATE`, `REJECTED`), danh sách đề xuất chờ duyệt từ `company_address_matches.csv`, danh mục nguồn/giấy phép và bảng **Đối chiếu ngõ ngách**.

### Bước 3 · Đọc hồ sơ địa bàn, xếp hạng và đường ngõ trên bản đồ

- Quay về bản đồ nội bộ (`/?map=offline` hoặc bấm **Bản đồ** trên thanh điều hướng):
  - **Bốn bước:** trang mở ở tab **Chọn**. Chọn nhóm khách và ngân sách một ly để xem khách cần gì (giả định), bao nhiêu món mẫu nằm trong ngân sách và phường nên xem trước. Bấm tên phường để mở **Hồ sơ**, bấm **So sánh 5 phường đầu** để sang **Xếp hạng**, rồi sang **Vị trí** để chọn điểm và lập danh sách xác minh. Thứ hạng ở tab Chọn theo từng nhóm khách, khác thứ hạng ở tab Xếp hạng.
  - **Đi qua lại với Phân tích:** hồ sơ phường, bảng so sánh, cửa hàng A, danh sách gợi ý và thẻ ô lưới đều có liên kết mang lựa chọn sang Phân tích; các tab Phân tích cũng có liên kết mở đúng chỗ trên bản đồ.
  - **Cụm điểm:** nhìn xa thì các điểm gần nhau gộp thành vòng tròn có số, bấm để phóng to. Cụm tô kín là điểm quan tâm, cụm nền trắng viền xanh là doanh nghiệp (bật ở nhóm **Doanh nghiệp**).
  - **Tô màu địa bàn:** chọn chỉ số tô màu (dân số, mật độ, đối thủ, khoảng trống quán cà phê…) và chỉnh thanh **Độ đậm lớp màu**.
  - **Hồ sơ địa bàn:** bấm nút **Xem phường thí điểm Cầu Giấy** (mã `00166`) hoặc bấm bất kỳ xã/phường nào trên bản đồ để xem dân số, đối thủ, điểm hút khách và nguồn số liệu ở tab **Hồ sơ** bên phải.
  - **Xếp hạng thử nghiệm & Độ ổn định:** mở tab **Xếp hạng**, kéo 3 thanh trượt trọng số (`Quy mô khách`, `Tiếp cận`, `Cạnh tranh`) hoặc bấm **Về trọng số mặc định**. Không có thanh nhu cầu trực tiếp vì nhóm không khảo sát khách hàng.
    - Danh sách chia ba nhóm: **Nên khảo sát tiếp** (từ 60 điểm), **Điểm dưới 60** và **Chưa đủ dữ liệu** (đóng sẵn, bấm để mở). Nhóm cuối không phải là điểm thấp. Mốc 60 do nhóm tự đặt, chưa được kiểm định.
    - Tích chọn **So sánh** trên 2–5 địa bàn để mở bảng so sánh trực tiếp.
    - Mở mục **Độ ổn định** để xem số địa bàn luôn giữ nhóm đầu khi thay đổi từng trọng số đang dùng `±20%` (tính đồng thời hạng tốt nhất, thấp nhất và số lần vào nhóm đầu).
  - **Đường phố và ngõ:** phóng gần vào một phường (khung nhìn tối đa `0,13°` mỗi trục), mở mục **Đường phố và ngõ**, tích **Hiện đường trong vùng nhìn** và chọn **Ngõ, ngách và hẻm** (ngõ màu cam, đường khác màu xám). Có thể tìm theo tên đường trong vùng nhìn.
  - **Doanh nghiệp (danh bạ gốc):** chỉ bật khi muốn xem riêng từng tầng bằng chứng (`V A B`, `C I E`, chỉ dẫn `F G Q`, mốc `N Z L T`, mẫu `D`). Dùng nút **Chỉ đã duyệt** (51 hồ sơ) hoặc **Đã duyệt và OSM mức A** để lọc nhanh theo độ tin cậy.

### Bước 4 · Phân tích tổng quan, so sánh mặt bằng và theo dõi trong Studio (`/studio`)

Chọn **Nhóm ngành** ở cột trái (9 ngành OSM, mặc định `Cà phê`):

1. **Tổng quan:** xem biểu đồ **Tám địa bàn cao nhất** (đổi thước đo giữa chỉ số nhu cầu, mật độ trên 10.000 dân, trên km², số đối thủ, dân số…), bấm vào từng dòng để thêm/bỏ khỏi bảng **So sánh địa bàn đã chọn**, hoặc tìm theo tên/mã 5 chữ số trong **Danh sách địa bàn**.
2. **Mặt bằng:** bấm **Thêm mặt bằng** hoặc **Đặt trên bản đồ** rồi bấm lên bản đồ WeMap, kéo số để chỉnh; cũng có thể nhập tay. Chọn 2–8 mặt bằng tại Hà Nội cùng **Bán kính (m)** (`100–3.000 m`) rồi bấm **So sánh**. Đặt **Tên phương án** và bấm **Lưu phương án** để lưu vào tài khoản (chưa đăng nhập thì lưu trên trình duyệt); dùng hộp **Mở phương án đã lưu** hoặc **Xóa bản lưu** khi cần.
3. **Doanh nghiệp:** tra cứu hồ sơ danh bạ theo **Độ tin cậy của vị trí** và **Nguồn ngành nghề**; mục **Ưu tiên xác thực địa chỉ** mô phỏng 0–30 lượt ưu tiên ngõ nội thành mà không gọi WeMap.
4. **Theo dõi:** chọn địa bàn ở Tổng quan, sang tab **Theo dõi** và bấm **Theo dõi địa bàn đã chọn** để ghi nhận thay đổi cục bộ trên trình duyệt (tự đối chiếu khi mở trang, bấm **Cập nhật dữ liệu** hoặc mỗi 5 phút lúc trang đang mở).

### Bước 5 · Chuyên đề cà phê & chọn vị trí thí điểm Cầu Giấy (`/studio#demand`)

Mở trực tiếp `/studio#demand` (hoặc bấm tab **Nhu cầu và giá** ở cột trái Studio):

1. **Khối chuyên đề cà phê toàn Hà Nội (đầu trang `#demand`):**
   - Đọc 4 chỉ số tổng quan: **7.601 điểm cà phê sau gộp** (từ 1.561 điểm OSM gốc và 6.068 từ lớp ăn uống bổ sung, đã gộp 28 cặp trùng tên trong 20 m khác nguồn; 2.352 điểm gần nhau trong 35 m cần đối chiếu thêm).
   - **Tìm và lọc:** gõ không dấu `cau giay` vào ô **Tìm xã, phường (không dấu hoặc mã)**, hoặc nhập ngưỡng vào **Số quán tối đa (sau gộp)** để tìm địa bàn ít quán quan sát được; bấm **Xóa lọc** để về toàn bộ danh sách.
   - **Bảng đối chiếu trước – sau và xếp hạng:** so sánh trực tiếp `OSM gốc`, `Nguồn bổ sung`, `Sau gộp`, `So với OSM` và `Cần đối chiếu` cùng `Hạng` cơ hội thử nghiệm (mặc định đang chọn phường **Cầu Giấy · `00166`**: 51 OSM, 129 nguồn bổ sung, 179 sau gộp, hạng thử nghiệm 9/124; dấu `—` là chưa đủ dữ liệu như Minh Châu, Phúc Lộc).
   - **Chi tiết địa bàn đang chọn:** bấm một phường trong bảng hoặc chọn ở ô **Chọn xã, phường phân tích** để đọc:
     - **Khoảng trống tương quan thị trường** (mật độ trên km² và trên 10.000 dân, kèm lưu ý đối chiếu độ phủ).
     - **Needs & Wants (giả thuyết theo tín hiệu):** 3 nhóm *Người học*, *Người làm văn phòng*, *Người đi lại* kèm tín hiệu điểm bổ trợ và gợi ý kiểm chứng.
     - **Mức giá niêm yết tham khảo (VND):** giá thấp nhất, trung vị, cao nhất của 4 nhóm đồ uống (14 mức giá thực đơn chuỗi so với mốc tham khảo dưới 35.000 đ).
     - Mở **Nguồn dữ liệu và ghi chú phương pháp** để xem trích dẫn nguồn thứ cấp (iPOS.vn & Nestlé Professional, Q&Me) và đoạn **Giới hạn**.
2. **Khối `Chọn vị trí · Phường Cầu Giấy` (Lưới 250 m):**
   - Thử bộ lọc demo: nhập **Quán ngoài chuỗi tối đa trong ô** = `3`, chọn **Trường học gần nhất** = `Trong 400 m`.
   - Quan sát bản đồ lưới SVG (Bắc ở trên; xanh đậm là điểm cao, xám là thiếu dữ liệu, nét đứt là tín hiệu yếu, viền cam là ô đang chọn). Bấm trực tiếp vào một ô phù hợp hoặc chọn trong danh sách **Ô phù hợp** để đọc điểm, độ tin cậy và **3 điểm hút khách gần nhất**.
   - **Lưu và mở lại phương án:** bấm **Lưu phương án** để lưu mã ô cùng bộ lọc vào trình duyệt (tối đa 20 phương án), sau đó chọn lại trong hộp **Mở phương án đã lưu**.
   - Đọc mục **Kiểm chứng trên chuỗi đã tách** (72/82 ô đủ tín hiệu; nhóm 17 ô đầu tính cả đồng hạng chiếm 23,3% diện tích chứa 1/10 điểm chuỗi kiểm tra) và dòng độ ổn định top 5 toàn Hà Nội.
   - Ở phần kiểm tra trên nhiều địa bàn, mở **Vì sao mô hình thua cách xếp theo dân số?** để xem từng phần của điểm ảnh hưởng thế nào.
3. **Phần dưới tab `#demand` (Nhu cầu nền & đơn hàng tổng hợp):**
   - Xem **Chỉ số nhu cầu theo địa bàn** (60% dân số + 40% POI bổ trợ), thử nhập **Giao dịch tổng hợp** theo tháng dạng `ma_xa,so_don` (không nhập thông tin cá nhân; cần ít nhất 5 cặp hợp lệ biến thiên để tính tương quan Spearman), và so sánh **Giá dự kiến (đ)** ở mục **Giá đồ uống tham khảo**.

### Bước 6 · Xuất báo cáo (PDF và Excel)

- **Báo cáo thị trường Studio:** ở mục **Báo cáo** trên cột trái Studio, bấm **Tải PDF** hoặc **Tải Excel** (`vietmarket-hanoi.pdf` / `vietmarket-hanoi.xlsx`). Hệ thống xuất theo các địa bàn đang chọn ở Tổng quan (hoặc toàn thành phố nếu chưa chọn), đính kèm kết quả so sánh mặt bằng hiện tại, bảng độ nhạy và phương pháp.
- **Báo cáo PDF kèm bản đồ lưới Cầu Giấy:** ngay trong khối **Chọn vị trí · Phường Cầu Giấy**, bấm **PDF kèm bản đồ** (`/api/v1/coffee/report.pdf?cell=...`) để tải bản PDF hiển thị toàn lưới 250 m và khoanh ô đang chọn.
- **Báo cáo của một dự án đã lưu:** vào **Dự án** (`/projects`), bấm **Tải PDF** ở dự án cần xuất; trên bản đồ, nút **Tải PDF bản đã lưu** hiện sau khi lưu. Trang **Báo cáo PDF** mở ra, lấy nền WeMap trong vài giây rồi tự tải tệp; không lấy được thì báo cáo dùng bản đồ vẽ từ OpenStreetMap. Báo cáo dùng lựa chọn đã lưu và tính lại số liệu lúc tải.

---

## 3. Phân biệt các lớp dữ liệu và thang điểm

### Không cộng chồng các lớp dữ liệu

| Nhóm lớp | Mục đích | Quy mô tham khảo (Hà Nội) | Nguyên tắc đọc |
|---|---|---|---|
| **Danh bạ doanh nghiệp gốc** (`V A B C I E`, `F G Q`, `N Z L T`, `D`) | Tra cứu hồ sơ đăng ký và bằng chứng vị trí | 19.468 hồ sơ hoạt động; 8.081 có mốc (3.340 điểm địa chỉ, 1.584 chỉ dẫn, 3.157 mốc); **chỉ 51 mức `V` đã duyệt** | Chỉ dẫn `F/G/Q` và mốc `N/Z/T/L` không phải vị trí trụ sở; `D` chưa có tọa độ. |
| **Độ phủ doanh nghiệp** (`coverage`, `additional`, `consensus`, `refinement`) | Đối chiếu thêm mốc offline cho hồ sơ chưa có điểm | `coverage`: 8.634 hồ sơ / 4.345 vị trí (gồm `additional`: 553, trong đó `consensus`: 55); `refinement`: 180 riêng | Mỗi `site_id` tính 1 lần. Không cộng `coverage` với danh bạ gốc; không cộng `refinement` vào độ phủ. |
| **Thị trường mở rộng** (`business`, `food`, `retail`, `rent`, `sale`, `economy`…) | Tra cứu 2 đợt dữ liệu mở rộng 26/12/2026 | 115.448 bản ghi `NEW_UNIQUE` (chưa xác minh) | Tách biệt giá **chào thuê** với **giá rao bán**, giữ nguyên đơn vị; không cộng vào số POI OSM hay danh bạ. |
| **Điểm kinh doanh gộp** (`outlets`, `outlet_food`, `outlet_retail`, `outlet_business`) | Nhìn bức tranh mật độ cơ sở theo ngành | 67.599 bản ghi / 61.452 vị trí (18.310 ăn uống, 28.345 bán lẻ, 20.944 danh bạ & dịch vụ) | Nhiều cơ sở có thể chung địa chỉ. Không cộng các lớp gốc vào tổng này; giữ `companies=off` trên bản đồ. |
| **Chuyên đề cà phê & Lưới 250 m Cầu Giấy** (`/studio#demand`) | Sàng lọc sâu ngành cà phê và thí điểm lưới 250 m | 7.601 điểm cà phê sau gộp; lưới Cầu Giấy 82 ô (72 ô đủ tín hiệu) | Lưới 250 m dùng riêng OSM đã tách mẫu chuỗi để kiểm chứng; không chia đều dân số xuống ô. |

### Không so trực tiếp giữa các thang điểm khác nhau

- **Điểm cơ hội trên bản đồ (0–100):** chuẩn hóa min-max theo 4 trọng số người dùng kéo; bỏ `demand` khi chưa có dữ liệu nhu cầu trực tiếp.
- **Chỉ số nhu cầu trong Studio (0–100):** 60% dân số + 40% POI bổ trợ (mỗi biến chia cực đại thành phố); có thêm cột kết hợp 70/30 khi nhập đơn hàng tổng hợp.
- **Điểm ô lưới 250 m Cầu Giấy (0–100):** 60% số điểm hút khách trong 400 m + 40% cạnh tranh thấp trong ô; loại ô dưới `15.625 m²` hoặc thiếu điểm hút khách.
- **Hạng áp lực cạnh tranh (`outlets`):** hạng `1, 1, 3` theo số điểm tuyệt đối của từng ngành, chưa chuẩn hóa theo diện tích hay dân số.

---

## 4. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân phổ biến | Cách xử lý |
|---|---|---|
| Chuyển sang nền nội bộ kèm thông báo lỗi `401` / `403` / `429` / `network` | Khóa WeMap thiếu quyền Web SDK / Vector Styles / Vector Tiles, sai tên miền được phép hoặc hết hạn mức | Tiếp tục làm việc trên `/?map=offline` (không tốn quota). Mở `/wemap-check` để kiểm tra cấu hình cục bộ; với `403` cần liên hệ quản trị khóa WeMap, với `429` dừng gọi trực tuyến. |
| Nút **Vẽ vùng** bị mờ, không vẽ được vùng khảo sát | Đang dùng bản đồ nội bộ SVG | Chức năng vẽ đa giác tự do hỗ trợ trên WeMap SDK cả khi dùng nền nội bộ; dùng chế độ chọn xã/phường hoặc tab **Mặt bằng** trong Studio để thay thế. |
| Bật **Hiện đường trong vùng nhìn** nhưng bản đồ báo yêu cầu phóng gần | Khung nhìn lớn hơn `0,13°` mỗi trục (hoặc chạm ngưỡng 6.000 đoạn đường) | Phóng to vào khu vực cấp phường/tuyến phố hoặc thu hẹp bằng bộ lọc tên đường. |
| Thấy banner `DỮ LIỆU DEMO` hoặc `Chưa có dữ liệu địa bàn` | PostGIS chưa nạp bộ dữ liệu Hà Nội | Nạp dữ liệu Hà Nội theo hướng dẫn cài đặt và tải lại trang. |
| Không tải được **Thị trường mở rộng**, **Độ phủ**, **Điểm kinh doanh** hoặc **Chuyên đề cà phê** | Thiếu tệp trong `data/processed/` hoặc backend chưa sẵn sàng | Kiểm tra các tệp `.sqlite`/`.json` trong `data/processed/`, kiểm tra `docker compose logs backend` rồi bấm nút tải lại trên giao diện. |
| Mở từ nút **Xem bản đồ** trong kết quả tra cứu chỉ thấy 1 điểm | Ô tìm kiếm đang giữ mã hồ sơ (`q=<id>`) để khoanh đúng điểm | Xóa mã trong ô tìm kiếm của bảng **Thị trường mở rộng** rồi bấm **Tìm kiếm** để xem lại toàn lớp. |
| Không lưu được phương án hoặc mất phương án sau khi đổi máy | Khi chưa đăng nhập, phương án chỉ lưu trên trình duyệt (`localStorage`); danh sách theo dõi luôn lưu như vậy | Đăng nhập trước khi lưu phương án, hoặc dùng cùng trình duyệt ở chế độ thường (không ẩn danh); tải PDF/Excel nếu cần lưu trữ hoặc chia sẻ sang máy khác. |
| Mở tệp CSV bằng Excel bị mất số `0` đầu ở mã xã (`00166`) hoặc MST | Excel tự ép kiểu số khi mở CSV trực tiếp | Dùng tính năng **Tải Excel (`.xlsx`)** từ Studio, hoặc khi nhập CSV hãy đặt định dạng cột mã xã/mã số là **Text (Văn bản)**. |

---

## 5. Giới hạn dữ liệu và nguyên tắc diễn giải

- **Chưa xác minh thực địa trên diện rộng:** Chỉ 51 hồ sơ mức `V` đã được duyệt; toàn bộ dữ liệu mở rộng, mốc bổ sung (`additional`/`consensus`), gợi ý ngành theo tên và bảng điểm kinh doanh gộp đều ở trạng thái chưa xác minh (`verified=false`).
- **Độ phủ nguồn mở không đồng đều:** OpenStreetMap và Overture Maps có thể thiếu điểm ở nhiều xã ngoại thành; ít điểm quan sát không đồng nghĩa với ít đối thủ thực tế.
- **Pháp nhân đăng ký khác cửa hàng đang hoạt động:** Tên và địa chỉ đăng ký doanh nghiệp không chứng minh cơ sở đang mở cửa phục vụ khách lẻ tại địa chỉ đó.
- **Giả thuyết và giá tham khảo:** *Needs & Wants* chỉ là giả thuyết từ tín hiệu POI bổ trợ (không có khảo sát khách hàng mới); giá cà phê và giá thuê/bán bất động sản là giá niêm yết hoặc giá chào công khai, không phản ánh mức sẵn lòng trả hay giá giao dịch thực tế.
- **Kết quả kiểm chứng thí điểm còn hạn chế:** Trên lưới 250 m Cầu Giấy (72/82 ô đủ tín hiệu), nhóm 17 ô đầu (23,3% diện tích) chỉ chứa 1/10 điểm chuỗi kiểm chứng — chưa vượt mốc tỷ lệ diện tích. **Không dùng điểm số của hệ thống làm căn cứ duy nhất để quyết định đầu tư hay thuê mặt bằng**; luôn kết hợp khảo sát thực địa, đếm lưu lượng thực tế và đối chiếu chi phí mặt bằng.
