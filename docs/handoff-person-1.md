# VietMarket Map Hà Nội · Bàn giao người 1

## Bản hiện hành · Anh/190–198

Studio → Nhu cầu và giá dùng GET /api/v1/coffee (research.evidence, reviews, validation) và /api/v1/coffee/{code} (personas, balance). Trường validation có thể null. Giữ nhãn giả định, đơn vị POI/km² và quán/10.000 dân, nguồn, giới hạn mẫu và hai kết quả kiểm chứng. [Phương pháp](customer-study.md).

Studio → danh bạ có bộ lọc layer=approved cho 51 hồ sơ đã duyệt trong 8.634 hồ sơ có mốc. Đọc coverage.views từ API tổng hợp, không cộng tập con vào tổng. Kiểm thử từ gốc dự án bằng `python frontend/tests/accept_customer.py --channel chrome` khi bản nộp đã chạy tại 18080. Không cần khóa.

## Nền bản đồ · Anh/184–189

Dùng gói VietMarket-Hanoi.zip mới và [chạy bản chấm](submission.md). Mở [trang chính](http://127.0.0.1:18080/) sau khi Docker báo Healthy. Mặc định là WeMap GL JS 0.0.4 chạy với nền nội bộ. Không dùng liên kết map=local khi cần trình diễn SDK vì liên kết đó ép SVG. Khi mở Studio, các liên kết về bản đồ sử dụng SDK nội bộ của bản chấm. Không cần đưa khóa vào ZIP.

- [Lớp kết hợp](http://127.0.0.1:18080/?map=offline&companies=off&layer=coverage) có 8.634 hồ sơ tại 4.345 cặp tọa độ. Chỉ 51 hồ sơ có cờ đã duyệt. Danh bạ gốc giữ 8.081 hồ sơ và 4.214 vị trí.
- [Lớp gần đúng](http://127.0.0.1:18080/?map=offline&companies=off&layer=proximity) gồm 249 trong 553 đề xuất. Đọc method, subtype, source_id và verified. Không cộng riêng với coverage. Các phương pháp bracket, corridor và village mang điểm quy ước, không phải xác suất. Đối chiếu theo hướng dẫn trước khi công bố.
- ZIP kèm company_coverage.sqlite mới. Git chỉ có mã và tài liệu. Nếu chạy bản phát triển, sao lưu dữ liệu cũ rồi dùng bản chụp mới tương ứng ở data/processed. Chạy bài thử SDK ngoài trình duyệt theo hướng dẫn. Các số liệu bên dưới thuộc phiên bản cũ.

## Bản trước · Anh/179–183

Khi chạy tests.accept_sdk, cho phép GET hồ sơ địa bàn ngay tại localhost để HTMX hiển thị phường đã chọn. SDK và phản hồi nền vẫn được cấp từ tệp hoặc giả lập trong bộ thử. [Hướng dẫn](submission.md) có đường dẫn riêng cho lớp gốc, độ phủ kết hợp và điểm kinh doanh.

Giải nén VietMarket-Hanoi.zip riêng rồi theo [hướng dẫn bản nộp](submission.md). Mở [bản đồ](http://127.0.0.1:18080/?map=local) và [Studio](http://127.0.0.1:18080/studio#demand). Không cần thay cơ sở dữ liệu phát triển. Gói ZIP có HTMX cục bộ đã kiểm tra SRI. API bản đồ nén gzip, trình duyệt được phép nhớ ranh giới, POI và đường trong 120 giây. Sau khi đổi dữ liệu phát triển hãy tải lại bỏ qua bộ nhớ đệm.

Kiểm tra tìm Cầu Giấy khi ngắt Internet sau bước build, mở ngõ, bật tắt lớp công ty, chuyển sang Studio, lọc lưới và xuất PDF. Giữ cảnh báo kiểm chứng ngay cạnh lưới. SDK thật với nền trực tuyến vẫn cần xác nhận quyền sau lỗi 403. [Kịch bản](user-guide.md).

## Bản phát triển trước đó · Anh/156–178

Lấy mã trên main và gói nội bộ **VietMarket-Ha-Noi-Anh156-178.zip**. Sao lưu các tệp đang dùng rồi chép năm tệp trong `data/processed/` của ZIP vào dự án. Giữ nguyên PostGIS và cấu hình riêng. Khi chạy Compose, dùng `docker compose up -d --build`. Không đưa dữ liệu hoặc khóa lên Git.

1. [Mở Studio → Nhu cầu và giá](http://127.0.0.1:8080/studio#demand). Tìm không dấu “cau giay”. Lớp thử nghiệm gộp 1.561 quan sát OSM và 6.068 từ lớp ăn uống. Sau khi gộp 28 cặp còn 7.601 bản ghi. Có 2.352 bản ghi được đánh dấu vì nằm gần một điểm đã có. Không coi đây là số quán chắc chắn khác nhau. Chưa đủ dữ liệu ở Minh Châu và Phúc Lộc.
2. Đọc ba nhóm nhu cầu và mong muốn. Đây là giả thuyết theo tín hiệu địa phương, kèm nguồn thứ cấp. Bảng giá so 14 giá menu với mốc tham khảo dưới 35.000 đồng. Không có khảo sát mới.
3. Cầu Giấy có 51 điểm OSM và 129 nguồn bổ sung, sau đối chiếu còn 179. Hạng cơ hội thử nghiệm là 9/124. Khi thử 7 kịch bản, Hà Đông, Nghĩa Đô, Bạch Mai và Tương Mai đều ở nhóm 5. Bảng bản đồ OSM cũ giữ nguyên để so sánh.
4. Trong lưới 250 m riêng cho Cầu Giấy, thử tối đa 3 quán ngoài mẫu chuỗi và trường cách không quá 400 m. Chọn ô, đọc ba điểm hút khách gần nhất, lưu và mở lại trên cùng trình duyệt. Lưu tối đa 20 phương án gồm mã ô và bộ lọc. Mở lại dùng dữ liệu đang cài. PDF hiển thị toàn lưới và đánh dấu ô đang chọn.
5. **Giới hạn kiểm chứng** có 72/82 ô đủ tín hiệu. Tính cả đồng hạng, nhóm 17 ô đầu chiếm 23,3% diện tích nhưng chỉ chứa 1/10 điểm chuỗi kiểm tra. Kết quả chưa vượt mốc diện tích. Không khuyến nghị đầu tư chỉ dựa trên điểm này.

Các API đọc là `/api/v1/coffee`, `/api/v1/coffee/start?group=office&budget=35000` (tab Chọn), `/api/v1/coffee/00166`, `/api/v1/coffee/grid?max_cafes=3&school_m=400` và `/api/v1/coffee/report.pdf`. [Phương pháp, nguồn và cách cập nhật](coffee-study.md). Máy có đủ nguồn tự kiểm tra thay đổi định kỳ, máy chỉ có ZIP dùng bản chụp. Nội dung bên dưới mô tả các đợt cũ.

## Bản trước · Anh/144–155

Lấy mã trên main, giải nén **VietMarket-Ha-Noi-Anh144-155.zip** rồi sao lưu tệp cũ và chép bốn tệp trong `data/processed/` vào dự án. Giữ nguyên PostGIS và cấu hình cục bộ. Không đưa ZIP hoặc dữ liệu lên Git. Dùng `docker compose up -d --build` nếu đang chạy Compose. Không cần khóa khi dùng liên kết bản đồ nội bộ.

1. [Mở lớp tất cả điểm kinh doanh](http://127.0.0.1:8080/?map=local&companies=off&layer=outlets). Giữ lớp danh bạ riêng ở trạng thái tắt. Toàn Hà Nội có 67.599 bản ghi tại 61.452 cặp tọa độ phân biệt. Cụm hiển thị số bản ghi. Phóng to rồi chọn điểm để xem nguồn và các cơ sở cùng vị trí.
2. Chọn một ngành và bật **Bản đồ nhiệt** để so sánh vùng tập trung trong khung nhìn. Vùng màu biểu diễn số bản ghi mỗi cụm tương đối với cụm đông nhất trong khung hiện tại. So sánh ở cùng mức thu phóng. Đây là chỉ báo trực quan, chưa chuẩn hóa theo km².
3. [Xem bảng so sánh](http://127.0.0.1:8080/studio#expansion). Mở bảng 126 địa bàn, chọn ngành rồi bấm tên xã hoặc phường. Hạng cạnh tranh dựa vào số lượng quan sát gồm 18.310 điểm ăn uống, 28.345 điểm bán lẻ và tiện ích, 20.944 hồ sơ danh bạ và dịch vụ. Chưa đo doanh thu hoặc xác nhận các cơ sở còn hoạt động.
4. API `GET /api/v1/expansion/summary` có `outlets`. Tra cứu tại `GET /api/v1/expansion?layer=outlets`. Thay bằng `outlet_food`, `outlet_retail` hoặc `outlet_business` để lọc ngành. Tổng số vị trí từng ngành có thể chồng lấn. Đọc `positions` cho số vị trí chung.

**Đối chiếu nguồn** gồm 8.385 mốc danh bạ và 59.904 dòng dịch vụ, ăn uống, bán lẻ. Đã gom 690 dòng lặp khi hiển thị. Bảng `aliases` lưu mã gốc và mã đại diện. Với hai dòng danh bạ, phải trùng tên, địa chỉ, tọa độ và trường mã đăng ký, có thể cùng thiếu mã. Không gộp hai dòng đã xác minh. Nhãn loại hình suy từ tên và nguồn. Danh bạ gốc giữ nguyên 8.385 mốc, trong đó 51 đã duyệt. 8 ứng viên trong bảng `suggestions` mới khớp tên và địa bàn, chưa tính là địa chỉ xác minh của 11.083 hồ sơ thiếu mốc riêng.

**Cập nhật** tệp `outlets.sqlite` là bản chụp riêng. Sau khi thay nguồn hoặc đồng bộ danh bạ, trên máy có đủ dữ liệu gốc chạy `python -m pipelines.outlet_index` từ backend rồi `python -m tests.accept_outlets`. Cần giữ CSV danh bạ và địa giới lịch sử đúng phiên bản để tái tạo bước so mã và gợi ý. Nếu máy chỉ có ZIP, dùng tệp đã đóng gói. Xem hướng dẫn các lớp cũ bên dưới.

Trong 690 dòng gộp, có **102** trường hợp trùng mã đăng ký và **588** trường hợp trùng hoàn toàn tên, địa chỉ và tọa độ nhưng cùng thiếu mã đăng ký. Cột `basis` phân biệt `registration` với `display_only`. Nhóm thứ hai chỉ gộp nhãn trên bản đồ, chưa kết luận trùng pháp nhân. Không có cặp chéo nguồn nào vượt đủ điều kiện gộp trong đợt này. Các điểm khác tên nhưng cùng vị trí vẫn giữ riêng. Tệp `bao_cao/goi_y_8.csv` có các mã để đối chiếu thủ công, chưa đưa vào lớp đã duyệt.

## Bản trước · Anh/138–143

Lấy mã trên `main` và gói nội bộ **VietMarket-Ha-Noi-Anh138-143.zip**. Sao lưu tệp trùng tên rồi chép ba tệp trong thư mục `data/processed/` của ZIP vào đúng thư mục trong dự án. Giữ nguyên cơ sở dữ liệu PostGIS hiện có. Nếu dùng Docker Compose, chạy `docker compose up -d --build` ở thư mục gốc. Gói dữ liệu dành cho nhóm, không đưa lên Git. Các số liệu từ Anh/137 trở về trước ở dưới chỉ dùng để đối chiếu lịch sử.

1. [Xem bản đồ chung](http://127.0.0.1:8080/?map=local&companies=off&layer=coverage) có **8.385 hồ sơ** ở **4.155 vị trí** trên 126 xã, phường. Giữ `companies=off` để tránh chồng lớp gốc. Nhãn cụm đếm mã hồ sơ. Chỉ **51** hồ sơ mang cờ đã duyệt.
2. [Mở 304 mốc bổ sung](http://127.0.0.1:8080/?map=local&companies=off&layer=additional) hoặc [lọc 55 mốc khớp OSM và Overture](http://127.0.0.1:8080/?map=local&companies=off&layer=consensus). 55 đã nằm trong 304. Lớp `refinement` có 180 gợi ý thay mốc cũ, không cộng vào tổng.
3. [Vào Thị trường mở rộng](http://127.0.0.1:8080/studio#expansion) để xem 126 địa bàn và bảng ngõ của 10 xã. Trong 1.162 hồ sơ được giao, 838 bản ghi lặp, 55 mốc đề xuất và 269 chờ duyệt. Một mốc cũ có địa chỉ xung đột được chuyển về chờ, nên màn hình hiện **1.163 đã xét, 270 chờ**. Xem `bao_cao/doi_chieu_1162.csv` để lọc đúng đợt.
4. Mở **Độ ổn định** trong bảng xếp hạng. API trả `stability` kèm số kịch bản, hạng tốt nhất, thấp nhất và số lần vào nhóm đầu. Dùng số API trả về để hiển thị, không cố định số xã đủ dữ liệu.
5. [Kiểm tra cấu hình WeMap](http://127.0.0.1:8080/wemap-check) không tiêu quota. Khi SDK báo 403, ứng dụng chuyển sang bản đồ nội bộ, giữ lớp, mã điểm và bộ lọc được hỗ trợ. Trang này không xác nhận quyền thật của khóa.

Máy chỉ có gói ZIP dùng bản chụp tĩnh. Máy chủ có đủ nguồn OSM thô, gói mở rộng và PostGIS sẽ kiểm tra thay đổi mỗi 120 giây. Sau lần đồng bộ thành công, tải lại trang để xem thời điểm cập nhật. [Xem cách kiểm tra, đồng bộ và xử lý lỗi](offline-review-143.md).

## Bản trước · Đối chiếu doanh nghiệp Hà Nội · Anh/126–137

Cập nhật mã, sao lưu tệp cùng tên nếu có và đặt **cả hai tệp** `market_expansion.sqlite` và `company_coverage.sqlite` trong `data/processed/`. Khi chạy Compose, dựng lại frontend và backend nếu đang dùng ảnh cũ. Không cần khóa WeMap để mở các liên kết nội bộ dưới đây.

1. Vào [Phân tích → Thị trường mở rộng](http://127.0.0.1:8080/studio#expansion), xem thẻ **Độ phủ doanh nghiệp Hà Nội**. Bảng theo địa bàn có đủ 126 xã/phường. Bấm một địa bàn để lọc danh bạ.
2. Mở [lớp kết hợp trên bản đồ nội bộ](http://127.0.0.1:8080/?map=local&companies=off&layer=coverage). 8.331 hồ sơ gồm 8.081 mốc cũ và 250 đề xuất mới. Mỗi hồ sơ lấy một mốc. Không cộng thêm lớp gốc.
3. Mở [250 đề xuất mới](http://127.0.0.1:8080/?map=local&companies=off&layer=additional) để kiểm tra riêng. Trong mục **Đối chiếu mốc cũ** có 180 gợi ý cho hồ sơ đã có chỉ dẫn. Không cộng 180 vào độ phủ. Các mốc mới đều chưa xác minh. Chỉ 51 hồ sơ gốc đã được duyệt.

[Tài liệu API, cách dựng lại và đánh giá theo hai đề bài](company-coverage-review.md). Số liệu bên dưới thuộc các đợt trước. Mốc 8.081 vẫn đúng với lớp danh bạ gốc.

## Hai đợt dữ liệu mở rộng ngày 26/12/2026

Mở [Phân tích → Thị trường mở rộng](http://127.0.0.1:8080/studio#expansion) hoặc [bản đồ nội bộ](http://127.0.0.1:8080/?map=local&companies=off) rồi mở **Thị trường mở rộng → Hiện điểm và cụm**. Trên điện thoại, vào tab **Lớp**. [Hướng dẫn nạp và kiểm tra](market-expansion.md) mô tả hai gói nguồn và API. Bản sao Git cần thêm tệp nội bộ `data/processed/market_expansion.sqlite` hoặc dựng lại từ hai thư mục export. Không đưa các tệp đó lên Git.

1. Chọn **Doanh nghiệp và dịch vụ**. Toàn thành phố có 13.249 bản ghi nguồn, gồm 1.741 tên dạng công ty/chi nhánh và 11.508 điểm dịch vụ. Chưa xác thực pháp nhân. Bộ lọc theo địa bàn trả 502 bản ghi cho Cầu Giấy, còn 103 ở mức tin cậy từ 0,90.
2. Chọn **Ăn uống và đồ uống** ở Cầu Giấy để xem 496 bản ghi. Thử **Xem bản đồ** ở một kết quả, liên kết mở nền nội bộ và khoanh đúng điểm. Khi muốn tiếp tục xem cả lớp, xóa mã trong ô tìm kiếm và bấm **Tìm kiếm**.
3. So sánh riêng **Giá chào thuê** với **Giá rao bán**. Giữ đơn vị gốc. Tin chưa có tọa độ chỉ xuất hiện khi tra cứu toàn thành phố. Xem danh sách ứng viên doanh nghiệp ở mục **Kiểm tra dữ liệu**.

Không cộng 115.448 bản ghi vào danh bạ, số POI hay số đối thủ. Bảng xếp hạng, mô hình nhu cầu, PDF và Excel hiện hành vẫn sử dụng dữ liệu nền đã có.

## Khắc phục lỗi nền WeMap và kiểm tra quyền truy cập

Mở [bản đồ nội bộ](http://127.0.0.1:8080/?map=local) để soạn bài hoặc thử dữ liệu mà không dùng quota. Trang này bỏ cả SDK và khóa trình duyệt, kể cả khi máy đã cấu hình WeMap. Dùng thêm `&companies=off` nếu muốn tự bật từng lớp.

### Cấu hình và phạm vi của khóa

- [Web SDK](https://docs.wemap.asia/vi/web-sdk) nhận `accessToken` khi tạo `wemapgl.Map`. Frontend lấy giá trị từ `WEMAP_ACCESS_TOKEN` sau khi bỏ khoảng trắng đầu cuối, dùng kiểu `wemap://osm-bright/style.json`. Chỉ đặt khóa được phép dùng công khai trong trình duyệt. Không ghi khóa vào mã nguồn, ảnh chụp, báo cáo hoặc URL của dự án.
- [Plugin tìm kiếm](https://docs.wemap.asia/vi/web-sdk/Plugins/we-geocoder) nhận `apiKey` trong `weGeoCoderProvider`. Chỉ khởi tạo plugin sau khi tải được kiểu nền. Khóa REST phía máy chủ `WEMAP_BACKEND_KEY` được cấu hình độc lập. Không chuyển khóa máy chủ xuống trình duyệt.
- [REST API](https://docs.wemap.asia/vi/api-docs) dùng tham số `key`. Kiểm tra quyền đọc [kiểu nền v2](https://docs.wemap.asia/vi/api-docs/maps/v2/vector-styles) và [ô vector](https://docs.wemap.asia/vi/api-docs/maps/v2/vector-tiles) riêng với chủ tài khoản. Một lần tìm địa chỉ thành công chưa chứng minh hai quyền này. Không tự ghép tham số vào URL do SDK sinh.

### Khi chạy thử

1. Mở trang gốc khi đã có quyền dùng dịch vụ. Cấu hình frontend qua môi trường cục bộ rồi tạo lại riêng container frontend nếu vừa đổi khóa. Nạp nền thật có thể sinh thêm yêu cầu ô bản đồ, phông chữ và ảnh. Không dùng cách tải lại liên tục để thử quota.
2. Nếu SDK không tải được, khởi tạo thất bại, không nạp được kiểu nền trong 18 giây hoặc báo 401, 403, 429, ứng dụng chuyển sang bản đồ nội bộ. Mã lỗi chỉ hiện khi trình duyệt cung cấp mã. Nếu trang chuyển chế độ, lựa chọn `companies=all` hoặc `companies=off` trên URL được giữ lại. Các lựa chọn tạm thời khác cần chọn lại.
3. Với 401, kiểm tra khóa và biến cấu hình. Với 403, gửi chủ tài khoản mã HTTP, thời điểm, dịch vụ và địa chỉ trang thực tế, ví dụ `http://127.0.0.1:8080`. Nhờ kiểm tra quyền Web SDK, nguồn truy cập được phép, thời hạn và hạn mức. Đối chiếu riêng nếu dùng `localhost` hoặc tên miền triển khai. Với 429, dừng yêu cầu trực tuyến. Không gửi khóa, URL truy vấn có thông tin xác thực hay bản ghi mạng thô.
4. Kiểm thử `tests.accept_sdk` bên dưới dùng SDK thật và kiểu nền giả lập. Bài thử bao gồm 401, 403 có và không có tiêu đề CORS phù hợp, 429, mất mạng và thiếu SDK. Cả hai ca 403 kiểm tra lớp ngõ và số hồ sơ trên bản đồ nội bộ. Bài thử này không xác nhận quyền trực tuyến của tài khoản.

### Kết quả chẩn đoán trên máy thử

Ngày 23/12/2026, bộ đo chuyển tiếp yêu cầu đọc kiểu nền mặc định do WeMap GL JS 0.0.4 tạo. Máy chủ trả 403 dạng HTML, không có tiêu đề CORS phù hợp cho nguồn trang. Khi trình duyệt không đọc được phản hồi, giao diện có thể báo lỗi kết nối dù mã HTTP ở tầng mạng là 403. Chưa biết dịch vụ có kiểm tra khóa trước khi từ chối hay không. Không lưu nội dung phản hồi, không thử lại tự động và chưa xác minh quyền tải ô vector. Khi cần hỗ trợ, gửi thông tin sau cho giảng viên hoặc quản trị viên qua kênh của nhóm.

> Nhóm VietMarket Map đang dùng WeMap GL JS 0.0.4 với kiểu nền osm-bright. Yêu cầu tải kiểu nền từ trang phát triển http://127.0.0.1:8080 nhận HTTP 403 dạng HTML. Thầy/cô có thể kiểm tra giúp nhóm quyền Web SDK, Vector Styles v2, Vector Tiles v2, nguồn trang được phép, hạn mức và nhật ký từ chối truy cập của dịch vụ không ạ? Nhóm có thể cung cấp thời điểm thử và thông tin môi trường qua kênh riêng.

## Anh/110–116 · Nền WeMap, đường ngõ và độ tin cậy của dữ liệu

Trên máy đã nạp bộ Hà Nội Anh/108, cập nhật mã từ `main` và dựng lại backend cùng frontend. Dùng đúng dự án Docker Compose và volume PostGIS hiện tại. Đợt này không có migration, không cần nạp lại dữ liệu. Số liệu bên dưới lấy từ bản cục bộ ngày 23/12/2026. Kho Git không chứa cơ sở dữ liệu hoặc khóa.

### Kiểm tra nhanh trên giao diện

1. Mở [bản đồ](http://127.0.0.1:8080/). Khi cần dùng nền WeMap, cấu hình `WEMAP_ACCESS_TOKEN` cho riêng frontend trong môi trường cục bộ rồi tạo lại container frontend. Dùng khóa được phép hiển thị phía trình duyệt và giới hạn theo tên miền nếu tài khoản hỗ trợ. Không gửi khóa qua chat, URL hoặc Git. Thiếu khóa thì dùng bản đồ SVG nội bộ. Hộp chọn nền bằng chữ tránh tải trước ảnh mẫu. Nạp nền, đổi nền, kéo bản đồ và tra địa chỉ bằng dịch vụ WeMap có thể tiêu quota.
2. Bật **Hiện đường trong vùng nhìn**, chọn **Ngõ, ngách và hẻm** rồi chọn xã/phường, ví dụ mã `00166`. Đoạn ngõ màu cam, đường khác màu xám. Chuyển sang **Trục đường chính**, thử tìm tên và thu nhỏ. Lớp OSM lấy từ PostGIS trên cả hai chế độ. Khung nhìn phải rộng và cao tối đa 0,13° để tránh tải cả 208.148 đoạn. Số đoạn phụ thuộc kích thước màn hình. Đường không tên, không có nhãn ngõ có thể chỉ xuất hiện ở **Tất cả đường**.
3. **Hiện toàn thành phố** cho 8.081 hồ sơ trên 4.214 vị trí ở 126 xã/phường. Trong đó 3.340 hồ sơ có điểm địa chỉ với nhiều mức chắc chắn, 4.741 chỉ có chỉ dẫn hoặc mốc. **Chỉ đã duyệt (V)** có 51 hồ sơ. **Đã duyệt và OSM mức A** có 1.378 hồ sơ, gồm 1.327 điểm OSM chưa duyệt. Không dùng điểm chỉ dẫn để suy ra vị trí trụ sở hay đếm đối thủ tại một mặt bằng.
4. Vào [Studio](http://127.0.0.1:8080/studio) → **Doanh nghiệp**. Kết hợp lọc nguồn ngành với độ tin cậy và tìm kiếm. Trong 19.468 hồ sơ sau khi bỏ hồ sơ bị loại hoặc che trùng, 1.693 có ngành từ danh bạ, 80 từ hồ sơ công khai, 11 từ cùng mã đăng ký, 5.129 gợi ý theo tên, 512 tên đa nghĩa và 12.043 chưa rõ. Không ghi gợi ý đè lên ngành gốc. Có 521 hồ sơ cần đối chiếu vị trí. Cờ cảnh báo xuất hiện khi điểm nằm ngoài hoặc thiếu ranh giới, cách đoạn đường đối chiếu trên 60 m, hoặc cùng địa chỉ có độ lệch trên 30 m theo một trục. Khoảng cách trống nghĩa là thiếu đoạn đường để đo. Các cờ chỉ phục vụ rà soát.
5. Trong **Nhu cầu & giá**, so chỉ số khi trọng số dân số là 40%, 60% và 80%, phần còn lại dành cho POI bổ trợ. Với cà phê, xem 14 giá niêm yết thuộc 4 nhóm món từ 5 thương hiệu. Giá menu không đo mức sẵn lòng chi. Chỉ nhập số đơn tổng hợp cùng ngành, cùng tháng theo từng dòng `mã_xã_5_chữ_số,tổng_đơn`, một dòng mỗi xã. Không nhập thông tin cá nhân. Thiếu dữ liệu khác với 0 đơn. Spearman cần ít nhất 5 cặp hợp lệ và cả hai dãy có biến thiên. Kết quả phản ánh tương quan thứ hạng, không chứng minh nguyên nhân. PDF/XLSX phân biệt toàn mẫu với các địa bàn được xuất. Bản cài không kèm đơn hàng thực tế.

### Hợp đồng API và kiểm thử

- `GET /api/v1/roads?bbox=105.79,21.01,105.83,21.04&alley=true&limit=1500&offset=0` trả GeoJSON, có `properties.alley`. Lọc thêm bằng `q`, `highway`. Thứ tự bbox là tây, nam, đông, bắc. Giao diện chờ 250 ms khi di chuyển, hủy yêu cầu cũ và giới hạn 6.000 đoạn. Nếu bị cắt, thu nhỏ vùng truy vấn. Ghi công © OpenStreetMap contributors, ODbL.
- `GET /api/v1/studio/verification?accuracy=check&budget=0&limit=20` trả `location_counts`, `industry_sources` cho toàn danh bạ và `matched` cho kết quả lọc. Các giá trị `accuracy` gồm `verified, strong, estimate, check, guide, missing`. Thử thêm `basis=name_keyword`. Tra cứu và hàng đợi xác thực đều chạy nội bộ. Cờ `check` được xét trước nhóm độ tin cậy. Nút lọc trên bản đồ dựa vào tầng gốc.
- `POST /api/v1/studio/dashboard` với `{"category":"cafe"}` trả `wards[].sensitivity`, `validation`, `prices.groups`. Khi đổi ngành, xóa mẫu đơn cũ. Báo cáo có mục **Độ nhạy** và **Phương pháp**.
- Từ thư mục `frontend` có Playwright và Chrome, dùng bộ Hà Nội đầy đủ, để trống khóa. Chạy `python -m tests.accept_roads --channel chrome` và `python -m tests.accept_evidence --channel chrome`. Để thử SDK cục bộ, đặt `BACKEND_URL` trỏ tới backend đang chạy, sau đó chạy `python -m tests.accept_sdk <đường-dẫn-gói-wemap-gl-js-0.0.4.tgz> --channel chrome`. Bài này kiểm tra SRI, chạy SDK thật với kiểu nền thử, chặn mạng ngoài và kiểm tra giữ lớp khi đổi nền. Việc xác nhận khóa và tải ô bản đồ trực tuyến là bước riêng.

## Bản Anh/109 · Kiểm tra trên trang chính

Sau khi nạp đủ dữ liệu Hà Nội, mở [trang chính](http://127.0.0.1:8080/). Các lớp doanh nghiệp tự bật khi có bộ địa giới Hà Nội đầy đủ. Chọn **Tắt hết** hoặc mở [bản đồ không bật sẵn doanh nghiệp](http://127.0.0.1:8080/?companies=off) để kiểm tra từng lớp. **Hiện toàn thành phố** trở về các xã, phường. Dùng ô **Địa giới** để xem riêng cấp xã, cấp tỉnh hoặc cả nước.

Khi chưa cấu hình token, trang vẽ địa giới, đường và điểm bằng SVG từ API nội bộ. Nhấp điểm để xem hồ sơ cùng vị trí, lọc xã hoặc kéo để di chuyển. Bật POI theo nhu cầu. Chế độ này không có nền WeMap, tìm kiếm WeMap hay vẽ vùng tự do. Các tiện ích HTMX vẫn phụ thuộc CDN. Chỉ chạy kiểm tra `python -m tests.accept_guides http://127.0.0.1:8080` từ thư mục frontend trên bộ Hà Nội đầy đủ khi để trống token. Bài thử kiểm tra SVG thật và mô phỏng giao diện lập trình SDK có chặn mạng ngoài.

## Bản Anh/104–108

Mở [bản đồ Hà Nội](http://localhost:8080/) và chọn **Doanh nghiệp Hà Nội → Hiện toàn thành phố**. Bộ lọc cho phép chọn xã, phường rồi tìm theo mã, tên hoặc địa chỉ. **Tắt hết** xóa lựa chọn. Khi chưa bật SDK, dùng **Danh sách và tọa độ** để kiểm tra các lớp.

| Kết quả khi bật tất cả lớp | Số hồ sơ phân biệt | Diễn giải |
|---|---:|---|
| V, A, B, C, I, E | 3.340 | Có điểm địa chỉ với nhiều mức tin cậy. Chỉ 51 hồ sơ V đã duyệt. |
| F, G, Q | 1.584 | Chỉ dẫn ngõ hoặc ứng viên cần kiểm tra. Một hồ sơ có thể có nhiều chỉ dẫn. |
| N, Z, T, L | 3.157 | Mốc số nhà lân cận, địa danh, đoạn đường hoặc mốc địa bàn. |
| **Tổng có điểm** | **8.081** | **4.214 vị trí** trên 126/126 xã, phường. Có 7.381 hồ sơ ở phường và 700 ở xã. |
| D | 28 | Chỉ có thông tin địa bàn, tách khỏi 8.081 hồ sơ trên. |

So với Anh/103, thêm 3.157 hồ sơ có mốc hiển thị, giữ nguyên 3.340 điểm địa chỉ. Danh bạ gốc có 19.470 hồ sơ. Tổng số đối tượng GeoJSON là 8.461 do có nhiều chỉ dẫn trên cùng hồ sơ. Khi tính số doanh nghiệp hiển thị hãy đếm `site_id` duy nhất. Có 34 địa bàn dưới 5 hồ sơ có điểm, trong đó 13 địa bàn chỉ có 1. Mật độ điểm phụ thuộc vào chất lượng nguồn. Không dùng chỉ dẫn thay địa chỉ thật để tính cạnh tranh, nhu cầu hay khoảng cách.

### Cập nhật nhanh từ Anh/103 đã nạp đủ dữ liệu

Các lớp mới tính từ dữ liệu sẵn có. Không cần nạp lại danh bạ, tải OSM hay gọi WeMap. Từ gốc kho mã, sau khi cập nhật main và sao lưu cơ sở dữ liệu, chạy

```sh
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m pipelines.company_references --apply
docker compose exec backend python -m tests.accept_hanoi
```

Có thể chạy không có `--apply` để xem trước. Nếu thiếu tệp OSM hoặc chưa nạp tuyến, khôi phục gói đầy đủ và nạp theo mục 1. Sau mỗi lần thay danh bạ, lớp chính, lớp E, lớp chỉ dẫn hoặc dữ liệu OSM, tạo lại mốc bằng lệnh `company_references --apply` ở cuối quy trình.

### Cách dùng API và kết quả đối soát

- `GET /api/v1/companies/references/coverage` trả `summary`, `tiers` và `wards` trên toàn thành phố, bao gồm tất cả tùy chọn. Kiểm tra `point_sites=8081`, `positions=4214`, `point_wards=126`, `address_sites=3340`, `guide_sites=1584`, `reference_sites=3157`, `sample_sites=28`.
- `GET /api/v1/companies/references?tier=N&tier=Z&tier=T&tier=L&limit=2000&offset=0` trả GeoJSON của mốc mới. Lặp tham số `tier`, lọc theo `ward`, `q` hoặc `bbox` và tải tiếp theo `has_more`. Để hiện đủ ba nhóm, lấy thêm hai API `/companies/map` và `/companies/guides` ở mục 2 với tất cả lớp được bật. Giao diện tự thực hiện khi chọn **Hiện toàn thành phố**.
- N gồm 149 mốc số nhà lân cận. Z gồm 805 địa danh. T gồm 2.109 điểm giữa dọc các tuyến OSM đơn, liên tục, dài 5–800 m trong cùng địa bàn. Phóng từ mức 13 để xem đường nét đứt. Chiều dài tuyến không phải sai số định vị.
- L gồm 94 hồ sơ ở 25 xã, tham chiếu địa danh, khu công nghệ, mốc công cộng, cầu hoặc nút giao có tên tương ứng. Điểm là vị trí mốc. Giữ `is_address=false`, `verified=false` và `requires_confirmation=true`. Khi địa giới đổi, đối chiếu cả tên cũ có dấu và huyện theo [Nghị quyết 1286 năm 2024](https://xaydungchinhsach.chinhphu.vn/nghi-quyet-so-1286-nq-ubtvqh15-ve-viec-sap-xep-don-vi-hanh-chinh-cap-xa-cua-thanh-pho-ha-noi-119241122151657096.htm) và [Nghị quyết 1656 năm 2025](https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-quyet-so-1656-nq-ubtvQH15-sap-xep-cac-dvhc-cap-xa-cua-thanh-pho-ha-noi-nam-2025-119250616192433872.htm). Không suy toàn bộ xã bị chia tách về một địa bàn. Riêng Hòa Lạc cần địa chỉ ghi rõ khu công nghệ cao và khớp mốc OSM.
- Tối đa 5 mẫu bổ sung L và D cho mỗi xã được đối chiếu. D nằm trong `wards[].samples` và không có tọa độ. Nếu dữ liệu đợt khác chỉ có mẫu cấp xã, `area_label` dùng riêng để vẽ vòng rỗng của xã. Không dùng vị trí của nhãn làm tọa độ doanh nghiệp.

### Tệp nội bộ và tái xuất

Trong `bao_cao/`, mở `Ho_so_hien_thi_Ha_Noi_8081.csv` dưới dạng UTF-8 và đặt mã xã thành văn bản. CSV chọn một mốc cho mỗi hồ sơ, ưu tiên F rồi G rồi Q khi trùng chỉ dẫn. Cột `cac_lop` giữ danh sách lớp. `Diem_hien_thi_Ha_Noi.geojson` chứa tất cả 8.461 điểm kể cả chỉ dẫn bổ sung. Bảng `Do_phu_xa_phuong_Ha_Noi.csv` và `Do_phu_Ha_Noi.json` dùng để kiểm tra độ phủ. Dùng thư mục đích chưa tồn tại khi xuất lại

```sh
docker compose exec backend python -m pipelines.export_company_display /data/exports/ban_do_108
```

### Cài đặt và tích hợp

Mã nằm trên [nhánh main](https://github.com/PhamDucc/VietMarket-Map/tree/main). Dùng [bản đồ](http://localhost:8080/) để tra doanh nghiệp và [bảng phân tích](http://localhost:8080/studio) để so sánh thị trường. Khi không cấu hình khóa frontend, danh sách và tọa độ vẫn dùng được. Chỉ mở nền bản đồ WeMap với token khi được phép sử dụng quota. Giữ phần gọi WeMap từ backend ở chế độ tắt. Các lớp mới đọc dữ liệu đã nạp cục bộ.

### 1. Cài đặt và kiểm chứng

1. Sao lưu dữ liệu đang dùng. Cập nhật mã từ main. Khi cài mới, giải nén `VietMarket_Map_Ha_Noi_Anh104-108.zip` ngay tại gốc dự án để có thư mục `data/`. Nếu đã có đủ dữ liệu Anh/103, làm theo phần cập nhật nhanh ở trên. Gói nhỏ `Cap_nhat_Ha_Noi_Anh104-108.zip` chỉ chứa báo cáo, tài liệu và bảng kiểm tra tệp, không thay thế gói cài mới. Kiểm tra `SHA256SUMS.txt` trước khi nạp. Không đưa gói, danh bạ, khóa hay tệp môi trường lên Git.
2. Chạy `docker compose up -d --build` và `docker compose exec backend alembic upgrade head`. Migration 0011 lưu chỉ dẫn ngõ. Migration 0012 thêm bảng mốc riêng, không thay đổi điểm địa chỉ.
3. Khi cài mới, làm theo [quy trình nạp Hà Nội](https://github.com/PhamDucc/VietMarket-Map/blob/main/docs/research-hanoi.md) để nạp địa giới, dân số, OSM, danh bạ và lớp đã duyệt từ gói. Bỏ qua các bước thu thập trực tuyến. Sau khi có các lớp nguồn, chạy theo thứ tự dưới đây nếu chưa nạp đủ.

```sh
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_map.jsonl.gz --apply
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_extension.jsonl.gz --extension --apply
docker compose exec backend python -m pipelines.company_guides /data/exports/hanoi/company_guides.jsonl.gz --apply
docker compose exec backend python -m pipelines.company_references --apply
docker compose exec backend python -m tests.accept_hanoi
```

Nếu trình nạp báo sai danh bạ, kiểm tra phiên bản và các thay đổi đã duyệt tại máy. Nạp thử tệp chỉ dẫn bằng cách bỏ `--apply`. Đối chiếu dữ liệu trước khi ghi thay thế.

### 2. Lớp doanh nghiệp trên bản đồ

Trong **Doanh nghiệp Hà Nội**, bật từng nhóm. Tìm theo tên, mã hồ sơ hoặc địa chỉ trong các lớp đang bật. Mở **Danh sách và tọa độ** khi chưa có bản đồ nền. Các hồ sơ trùng tọa độ dùng chung một điểm với màu của lớp ưu tiên cao nhất. Bấm điểm để xem từng hồ sơ và loại bằng chứng.

| Phạm vi truy vấn địa chỉ | Hồ sơ | Vị trí phân biệt |
|---|---:|---:|
| V, A, B mặc định của API | 1.825 | 637 |
| V, A, B, C, I | 2.837 | 1.193 |
| V, A, B, C, I, E | 3.340 | 1.527 |

- **V** gồm 51 hồ sơ đã duyệt. **A** gồm 1.327 khớp OSM mạnh. **B** gồm 447 và **C** gồm 552 điểm tham khảo. **I** gồm 460 và **E** gồm 503 điểm ước tính. Mọi lớp ngoài V đều chưa được xác minh. Không dùng số điểm như số cửa hàng độc lập.
- Lấy đủ sáu lớp bằng `GET /api/v1/companies/map?tier=V&tier=A&tier=B&tier=C&tier=I&tier=E&limit=500&offset=0`. Đối chiếu tổng bằng `GET /api/v1/companies/map/coverage?include_extended=true`. Phân trang tới khi `has_more=false`. Tọa độ GeoJSON theo thứ tự kinh độ, vĩ độ.
- Ở bản Anh/103 so với Anh/95, thêm 17 hồ sơ tại 9 phường, tăng ròng 6 vị trí. Có 13 tham chiếu cùng đường bao tòa nhà, 1 số nhà ngõ được phân biệt bằng địa bàn, 2 nội suy cùng địa chỉ trong ngõ và 1 địa chỉ trùng bản ghi đã ước tính. Giữ nguyên 3.323 điểm hồ sơ trước đó. Còn 15.437 hồ sơ có địa chỉ chờ đối chiếu, 691 thiếu địa chỉ và 2 bị che do trùng mã cùng địa chỉ với hồ sơ đã duyệt.
- Tệp `bao_cao/Ho_so_co_toa_do_Ha_Noi_3340.csv` chứa toàn bộ điểm địa chỉ. `bao_cao/Bo_sung_OSM_Ha_Noi_17.csv` chứa phần tăng. Khi mở CSV, đặt mã địa bàn và mã số doanh nghiệp thành văn bản để giữ số 0 đầu.

#### Chỉ dẫn ngõ và ứng viên cần kiểm tra

| Lớp | Hồ sơ khi bật tất cả tùy chọn | Vị trí | Cách đọc |
|---|---:|---:|---|
| F | 367 | 300 | Điểm giữa dọc ngõ dài tối đa 100 m, có lối vào và tuyến đầy đủ. Vẽ thêm đường từ `properties.route`. |
| G | 1.582 | 1.100 | Giao điểm với tuyến cha. Dùng để tiếp cận ngõ. |
| Q | 15 | 12 | Có bằng chứng nhưng cần duyệt. Ẩn mặc định. |

Các lớp có thể trùng hồ sơ. Mặc định `GET /api/v1/companies/guides` lấy F, G và loại ngách suy đoán, trả 1.429 hồ sơ sau khi loại trùng. Bật toàn bộ cho 1.584 hồ sơ khác với nhóm 3.340 điểm địa chỉ. Có 1.964 đối tượng và 1.412 vị trí chỉ dẫn. Đếm theo `site_id` hoặc đọc `distinct_sites`. Không cộng F/G/Q vào độ phủ địa chỉ, thống kê đối thủ hoặc chấm điểm mặt bằng.

```http
GET /api/v1/companies/guides?tier=F&tier=G&tier=Q&include_recovered=true&limit=500&offset=0
GET /api/v1/companies/guides/coverage?tier=F&tier=G&tier=Q&include_recovered=true
```

- Cả hai nhận `ward`, `bbox` theo điểm và `q`. Lặp tham số `tier`. Giữ `verified=false`, `is_address=false`, `requires_confirmation=true`. Thêm chú thích khi `recovered=true`. Số `footprints` là số đường bao nhà gần tuyến, không chứng minh số nhà.
- Trong 1.718 hồ sơ khớp tuyến ở Anh/95, 10 đã có điểm. Trong 1.708 hồ sơ còn lại, 1.363 có chỉ dẫn. Nhóm 178 ngách suy đoán trước đây có 148 hồ sơ có chỉ dẫn. Xử lý thêm tiền tố tầng và tổ dân phố đem lại 73 hồ sơ chỉ dẫn khác. Đối chiếu `bao_cao/Chi_dan_ngo_Ha_Noi_1584_ho_so.csv` theo cặp mã hồ sơ và lớp. `lane_audit.csv` là bảng gốc của Anh/95.
- Đã thử giấu 398 số nhà OSM. Phương pháp cũ dự đoán được 110, trong đó 1 sai hơn 50 m. Nhóm chỉ dành cho kiểm tra có 19 dự đoán, 4 sai hơn 50 m, sai lớn nhất 286,3 m. Chỉ 2 dự đoán mới đủ mốc đối chứng. Cỡ mẫu này chưa đủ để suy rộng độ chính xác. Xem `bao_cao/Kiem_dinh_ngo_Ha_Noi_Anh103.json`.
- Chạy `python tests/accept_guides.py http://localhost:8080` trong thư mục frontend đã cài Playwright và Chromium. Bài thử dùng bộ mô phỏng bản đồ, chặn truy cập bên ngoài, kiểm tra bộ lọc, tải lại kiểu bản đồ, tìm kiếm và danh sách. Chưa thử với SDK trực tuyến.

#### Tái tạo dữ liệu nếu cần

Dùng bản sao riêng của **gói Anh/84–95** và PBF Hà Nội cùng kỳ. Cài môi trường Python của dự án có Shapely và osmium. Chạy từ gốc kho mã, chọn đường dẫn đầu ra chưa tồn tại. Các bước này không cần thiết để chạy giao diện.

```sh
cd backend
python -m pipelines.hanoi_footprints ../../vn-hanoi.osm.pbf ../data/raw/vn_34.geojson ../../buildings.gz
cd ..
python tools/business/navigation_export.py data/exports/hanoi data/raw ../buildings.gz ../audit-103
```

### 3. Bảy dịch vụ nghiên cứu thị trường

Mọi đường dẫn API trong bảng có tiền tố `/api/v1/studio`. Frontend đi qua proxy cùng nguồn. Chọn nhóm ngành trước, dùng mã xã/phường 5 chữ số dạng chuỗi để giữ số 0 đầu.

| Dịch vụ | Cách dùng và dữ liệu |
|---|---|
| Bảng điều khiển | `POST /dashboard` với `{"category":"cafe"}`. Tổng hợp 126 địa bàn, 8.807.523 dân và 14.723 POI thuộc đúng một vùng. 6 POI ngoài vùng không được tính. |
| Cạnh tranh | Chọn tối thiểu hai thanh hoặc tên phường trong Tổng quan. So sánh POI cùng ngành theo số tuyệt đối, mỗi 10.000 dân và mỗi km². Số ít có thể phản ánh thiếu dữ liệu. |
| Nhu cầu và giá | Chọn địa bàn để xem POI bổ trợ và giả thuyết về nhóm khách. Chỉ số 0–100 dùng 60% dân số, 40% POI bổ trợ, mỗi biến chia cho cực đại toàn thành phố. Khi có đơn, cột riêng dùng 70% chỉ số nền và 30% số đơn chuẩn hóa cùng tháng. Cần hai địa bàn đủ dữ liệu và có ít nhất một đơn. Thiếu POI để trống điểm. Không suy ra doanh thu hay mức sẵn lòng trả. Giá chỉ có mẫu thực đơn cà phê. |
| So sánh mặt bằng | `POST /sites` nhận `category`, `radius` từ 100 đến 3.000 m và 2–8 phần tử `sites` gồm `name`, `lng`, `lat`. Dân số ước lượng theo diện tích giao. Lưu, mở lại và xóa phương án trên trình duyệt. |
| Xác thực địa chỉ | `GET /verification?budget=0&limit=20&offset=0&q=`. Ưu tiên ngõ nội thành, gom địa chỉ trùng, tách trường hợp đã có bằng chứng cục bộ. Khoảng 0–30 chỉ dùng để mô phỏng số lượt, không truy vấn quota thật. Bộ lọc q áp dụng cho danh bạ, hàng đợi tính toàn thành phố. |
| Cảnh báo địa điểm | Chọn địa bàn, vào Theo dõi, lưu mốc so sánh. Phát hiện mã POI mới kể cả khi số lượng không đổi và thay đổi dân số hoặc dữ liệu POI. Kiểm tra khi mở trang, đổi ngành, cập nhật hoặc mỗi 5 phút lúc trang hiển thị cho ngành đang chọn. Lưu tối đa 100 sự kiện cục bộ. Không gửi email, không chạy nền khi đóng trang. |
| Báo cáo | `POST /report` nhận `format` là `pdf` hoặc `xlsx`, `study` như dashboard, `wards` là các mã đã chọn, tùy chọn `comparison` như trên. Để trống danh sách mã để lấy toàn thành phố. Nhận tệp nhị phân. |

Ví dụ cấu trúc giao dịch tổng hợp để kiểm thử. Đây là dữ liệu minh họa, không lưu vào danh bạ hoặc cơ sở dữ liệu. Nhập tổng theo tháng và cùng kênh, cùng nhóm ngành. Đổi ngành sẽ xóa mẫu đang nhập.

```json
{"category":"cafe","period":"2025-01","transactions":[{"ward":"00004","orders":0},{"ward":"00008","orders":25}]}
```

Danh bạ trong Studio có thêm 80 ngành công khai, trong đó 79 hồ sơ có mã đăng ký dùng được. Chỉ ghép khi đúng mã hồ sơ, tên, địa chỉ và URL. `public_detail` đến từ tệp bổ sung, `registration` dựa trên hồ sơ cùng mã, `name_keyword` chỉ là gợi ý theo tên. Không thay đổi trường gốc trong các API cũ. Nhãn chi nhánh, văn phòng đại diện, điểm kinh doanh và trụ sở phụ thuộc cụm từ tường minh. Dùng `registered_address` cho các trường hợp còn lại.

### 4. Kiểm tra nhanh trước khi demo

- Khi đã có Playwright và Chrome, chạy từ `frontend` bằng `uv run python -m tests.accept_studio --channel chrome` để kiểm tra cả bảy dịch vụ trên bản cài Hà Nội. Trình duyệt kiểm thử chặn các yêu cầu bên ngoài máy.
- Mở `/studio`, chọn Cà phê và kiểm tra 1.561 POI cùng ngành. Chọn hai phường, đổi thước đo trên biểu đồ và mở bảng so sánh.
- Tạo phương án hai mặt bằng, mở lại sau khi tải lại trang, chạy so sánh rồi xuất cả hai định dạng. Đảm bảo PDF đọc được dấu tiếng Việt và Excel giữ số 0 đầu của mã.
- Theo dõi hai địa bàn. Cập nhật cùng dữ liệu không được phát cảnh báo trùng. Thay đổi ngành không được so với mốc ngành khác.
- Thử ngân sách 0 và 4. Trường `calls` luôn bằng 0. Giao dịch, phương án và theo dõi không cần phiếu khảo sát.

## Hướng dẫn bản đồ và các chức năng đã có

Thông tin cài đặt và số liệu mới ở trên được ưu tiên hơn các mốc lịch sử. Các đường dẫn trong các phần tiếp theo dùng tiền tố `/api/v1`.

### 1. Địa bàn và danh bạ

1. Mở Hà Nội bằng `GET /regions?level=xa_phuong&parent=01`. Tách viền thành phố khỏi lớp tô màu cấp xã. Dùng `/roads` và `/companies/map` theo `bbox` khi thu phóng, phân trang bằng `limit` và `offset`. Tìm cả bốn loại đối tượng qua `/search/places?kind=all&q=Cau%20Giay`.
2. Tải `GET /companies/communes` khi mở bảng xã. Mỗi dòng trong `results` có `ward`, `name`, `examples`. Dùng `site_id` để mở hồ sơ. Giới hạn 5 mẫu mỗi xã, ưu tiên điểm địa chỉ. Tránh gọi lại khi rê bản đồ.
3. Với `basis=address_point`, tìm điểm bằng `/companies/map?q=<site_id>` theo đúng lớp được bật. Với `address_text` hoặc `historic_overlap`, chỉ hiện tên và địa chỉ trong danh sách. Có thể tô sáng vùng xã. Không ghim tâm xã hay tính các hồ sơ này vào số điểm.
4. Xem `GET /companies/address-context?site_id=<site_id>`. Đối chiếu `ward_code` và `text_ward`. Nếu `conflict=true`, hiển thị cả hai mã, để người dùng kiểm tra và giữ nguyên địa chỉ. Chỉ `has_address_point=true` mới có bằng chứng cấp điểm. Địa bàn cũ được gợi ý khi ranh cũ nằm từ 99% trong một đơn vị hiện hành và không phát hiện trùng tên, khác huyện trong dữ liệu đối chiếu. Đây là gợi ý từ dữ liệu mở.
5. Mở `GET /companies/industries?limit=50&offset=0` hoặc lọc `site_id`. Phân biệt `registration` (hồ sơ cùng mã), `name_keyword` (từ khóa), `keyword_conflict` và `conflict` (cần kiểm tra). `unknown` chỉ tính trong tổng hợp. Giữ ngành đăng ký gốc, không đếm đối thủ từ gợi ý này.
6. Đối chiếu với `GET /data/quality`. `by_unit_type` tách xã và phường. `active_sites` loại hồ sơ bị che trùng hoặc đã từ chối, không xác nhận doanh nghiệp còn kinh doanh. `active_missing_industry` cùng mẫu với thống kê gợi ý ngành.

Truy vấn lại `/companies/communes` và `/companies/industries` sau khi đổi gói. Mẫu ngoại thành giới hạn theo xã và đã loại trùng. Không cộng số mẫu này vào tổng hồ sơ có điểm.

Nếu `historic_index=false`, kiểm tra tệp mới. Để tạo lại, từ thư mục `backend` với môi trường Python của dự án và gói đầy đủ, chạy `python -m pipelines.ward_crosswalk`. Khi tệp hỏng, API trả 503 để tránh dùng nhầm dữ liệu.

### 2. Khách hàng và cạnh tranh

- Mở `GET /market/insights?ward=00166`. Dùng `demand_evidence.observations.signals` để xếp hạng theo số trường, văn phòng, trạm giao thông và chợ trong cùng địa bàn. Hiển thị nhóm đồng hạng. Đọc `demand_evidence.hypotheses` cho giả thuyết nhu cầu, sản phẩm và cách đối chiếu. Bỏ qua mảng `hypotheses` ở cấp gốc nếu dùng bản chi tiết. Chỉ hiển thị một lần.
- Đọc `observations.cafe_labels` cho tối đa 10 tên phổ biến và `competition.comparison.rank_desc` để so mật độ quán trên 10.000 dân. `other_tied_areas` đếm địa bàn khác cùng hạng. Khi `comparison=null`, bỏ hạng. Ví dụ `00541` chưa ghi nhận quán trong OSM. Không kết luận thị trường ít cạnh tranh hay có nhu cầu cao.
- Xem `GET /market/prices?budget_vnd=35000`. Mỗi món có nguồn, ngày kiểm tra và `budget_delta_vnd` bằng giá trừ ngân sách. Số dương là vượt ngân sách. Không có ngân sách thì trường này bằng null. Giá có thể khác giữa các chi nhánh và cỡ ly.
- Với `POST /market/recommendations`, mở `results[].evidence.factors` để giải thích điểm số, phạm vi, trọng số và nguồn. Có thêm điểm giao thông trong nhóm thu hút khách, trừ nhóm đang xét cạnh tranh. Hiển thị `limits`. Khi `top_tie=true` hoặc `status=insufficient_comparison`, tránh chọn một vị trí thắng tuyệt đối. Khi `sensitivity=null`, ẩn độ dịch chuyển.
- Đổi nhãn khảo sát trống thành “Giả thuyết từ dữ liệu địa bàn”. Không dùng tỷ trọng POI làm tỷ trọng khách hàng, không suy ra doanh số hay mức sẵn lòng trả.

### 3. Kiểm tra trước khi demo

Từ `backend`, dùng môi trường dev có dữ liệu thật đã nạp, tắt gọi WeMap và chạy `python -m tests.accept_hanoi`. Lệnh chỉ đọc dữ liệu và gọi API nội bộ. Chạy `python -m pipelines.spatial_audit` để xem mã đối tượng cần đối soát. Gói hiện có 6 POI chưa nằm trong ranh xã và 890 đoạn đường không giao ranh xã. Không tự gán vào xã gần nhất. Kiểm tra hiển thị SDK thật là bước riêng khi nhóm được phép dùng quota.

## Kiểm tra dữ liệu và tìm doanh nghiệp

Giữ `ten_cu_tham_khao.csv` và `Loi_vao_ngo.geojson` trong `data/exports/hanoi/`. Giữ `data/raw/hanoi_network.npz` cùng kỳ với `hanoi_osm.json`. Dùng tọa độ [kinh độ, vĩ độ] và giữ số 0 đầu mã địa bàn.

Các đường dẫn dưới đây dùng tiền tố `/api/v1`. Frontend có thể chuyển tiếp GET và các POST phân tích trong danh sách cho phép. Gọi sau thao tác chọn của người dùng và bỏ kết quả cũ khi bộ lọc thay đổi.

| Mục tiêu | Cách gọi | Cách hiển thị |
|---|---|---|
| Kiểm tra dữ liệu | GET `/data/quality` | Hiển thị summary, wards và unassigned riêng. Đếm hồ sơ và vị trí riêng. |
| Tìm tên, địa chỉ, mã đăng ký | GET `/search/places?kind=company&q=HN-98645` | Giữ site_id, method, tier, source, verified. Chỉ vẽ nếu lng và lat khác null. |
| Xem lớp mở rộng | Thêm `extended=true` khi tìm. Khi vẽ dùng [các tier và phân trang](https://github.com/PhamDucc/VietMarket-Map/blob/main/docs/company-extension.md). | V là lớp đã duyệt. A/B tham khảo mặc định. C/I/E tùy chọn. Không vẽ R/N/Z thành trụ sở. |
| Kiểm tra xung đột | GET `/companies/enrichment?limit=50` | candidate và suggested_industry chỉ là gợi ý thẩm định. |
| Tra tên cũ | GET `/regions/aliases?q=bach%20khoa` | Cho chọn mã mới, kể cả khi chỉ có một gợi ý. |
| Tìm lối vào | GET `/regions/alley-entrances?site_id=...` | Tách biểu tượng lối vào, không cộng vào số điểm địa chỉ. |
| Dân số | GET `/regions/01/profile` | 8.807.523 người tham chiếu từ 126 xã/phường năm 2025. |

Mốc kiểm tra danh bạ Anh/108 gồm 19.470 hồ sơ, 691 thiếu địa chỉ và 17.775 thiếu ngành. Sáu lớp địa chỉ có 3.340 hồ sơ tại 1.527 vị trí thuộc 52 địa bàn. Chỉ 51 hồ sơ đã duyệt. Chưa có mẫu số để tính tỷ lệ bao phủ toàn bộ doanh nghiệp Hà Nội.

## Từ chọn phường tới quyết định

1. Mở `GET /market/segments?ward=00166` và `GET /market/insights?ward=00166`. Tách số liệu quan sát, giả thuyết về nhu cầu và bằng chứng còn thiếu. Không diễn giải số trường, văn phòng hoặc trạm xe thành số khách.
2. Bộ giá có 14 món thuộc bốn nhóm từ [Highlands](https://www.highlandscoffee.com.vn/vn/ca-phe-truyen-thong.html), [Cộng](https://www.congcaphe.com/thucdon), [AHA](https://menu.ahacafe.vn/), [The Coffee House](https://info.thecoffeehouse.com/collections/ca-phe-viet-nam) và [Trung Nguyên Legend](https://trungnguyenlegendcafe.net/product/express-sua-da/). Món [Legend Cà Phê Sữa Đá](https://trungnguyenlegendcafe.net/product/legend-ca-phe-sua-da-3/) là phiên bản 12 oz.
3. Với [ba dịch vụ thị trường](market-services.md), dùng `observed_rank` cho hạng có bằng chứng, `rank` để khám phá. Có 71/126 địa bàn có quan sát cafe. Thiếu dữ liệu cạnh tranh không chứng minh nhu cầu cao.
4. Gửi `POST /market/recommendations` với `{"ward":"00166","evidence_only":true}`. Bộ lọc yêu cầu có đối thủ và ít nhất 5 POI bất kỳ, chỉ là ngưỡng thử nghiệm. Đọc `sensitivity.shift_m` khi có. Không dùng số cố định từ bản trước.
5. Gửi `POST /market/isochrones` với `{"lng":105.8,"lat":21.03,"mode":"walk","direction":"inbound","minutes":[5,10,15]}`. Dùng inbound khi khách đi tới cửa hàng, outbound khi xuất phát từ cửa hàng. Các vùng tích lũy không cộng dồn. Với `POST /locations/analyze` gửi lng, lat và đọc counts đủ chín nhóm cùng company_sites_by_tier.

Giữ ghi công © OpenStreetMap contributors, ODbL 1.0 trên lớp OSM và WeMap trên nền. Tệp nội bộ, khóa và biến môi trường nằm ngoài Git.

## WeMap và dữ liệu dự phòng

Backend mặc định ở chế độ ngoại tuyến. Để kiểm thử khi chưa được cấp thêm lượt, dùng các ví dụ dưới đây và **không khởi tạo SDK với token thật**. Mở trang có token hoặc gõ vào WeGeocoder gốc của SDK có thể phát sinh truy vấn riêng. Không chạy đồng thời hai thanh tra cứu cho cùng một thao tác.

| Đích | Yêu cầu mẫu sau tiền tố `/api/v1` | Cách dùng |
|---|---|---|
| Kiểm tra trạng thái | GET `/wemap/status` | `enabled`, `used`, `remaining` áp dụng cho tiến trình backend. `provider_quota=null` nghĩa là chưa biết quota tài khoản. |
| Chuẩn bị xác minh | GET `/wemap/queue?offset=0&limit=20` | Nhóm địa chỉ chuẩn hóa, loại nhóm chỉ gồm A/B, ưu tiên số hồ sơ cần xác minh và hồ sơ mới có tuyến. Dùng site_id của dòng để mở chi tiết. Xem danh sách không gọi mạng. |
| Mở hồ sơ | POST `/wemap/company` với `{"site_id":"HN-98645"}` | Đọc `local`, `candidates`, `reason`. Giữ riêng điểm gốc và ứng viên. Chỉ V được gắn nhãn đã duyệt. |
| Tìm tổng hợp | POST `/wemap/search` với `{"q":"Cầu Giấy","kind":"all","limit":8}` | Hiện hai nhóm `wemap` và `local`. Dùng `preferred` để sắp thứ tự. Giữ tra cứu mã số thuế và mã hồ sơ trong hệ thống. |
| Đối chiếu POI | POST `/wemap/poi` với `{"center":[105.8,21.03],"q":"Cafe","category":"cafe","radius_m":800}` | Kết quả theo tên trong bán kính. Bộ lọc ngành chỉ áp dụng cho POI nội bộ. Không cộng hai danh sách để thống kê. |
| Chỉ đường | POST `/wemap/directions` với cặp điểm bên dưới | Vẽ `geometry` dạng LineString. Đọc mét từ distance_m, giây từ duration_s và nhãn nguồn từ source. |
| So sánh khả năng tiếp cận | POST `/wemap/location` với cùng cặp điểm và thêm `"target_minutes":10` | Đọc trip, within_target, straight_m và destination_analysis.rings. Chỉ đo một chuyến tới điểm bán. |

```json
{
  "origin": [105.8, 21.03],
  "destination": [105.801, 21.031],
  "mode": "walk",
  "request_wemap": false
}
```

Ví dụ minh họa định dạng. Khi demo, chọn hai điểm gần nhau trên đường ở Hà Nội. Chấp nhận `walk` và `motorbike`. Khi WeMap tắt, hết ngân sách hoặc lỗi, tuyến dự phòng sử dụng mạng OSM có hướng, hai điểm cách nhau tối đa 5 km đường thẳng và cách đường phù hợp tối đa 100 m. Giới hạn vùng tìm đường có thể bỏ sót tuyến vòng xa. Đọc `fallback_reason` nếu dùng dự phòng, hiển thị thông báo nếu 422 hoặc 503. Không tự vẽ tuyến thay thế.

### Kiểm tra trước khi bật trực tuyến

- Gọi các API phân tích khi bấm nút. Với ô tìm kiếm, đợi ngừng gõ 500 ms, bỏ yêu cầu cũ, tránh gửi một lần cho mỗi phím. Không tự gửi cả hàng đợi.
- Một yêu cầu ngoại tuyến có thể trả `not_requested`, `offline` hoặc `saved`. Proxy frontend trả 403 nếu yêu cầu gọi thật. Chỉ gửi `request_wemap=true` trực tiếp tới backend nội bộ sau khi được duyệt ngân sách, có khóa backend riêng và bật chức năng phía server. Không nhập khóa vào tham số JSON, trình duyệt, Git hay tài liệu.
- Khi triển khai thử, chỉ dùng một tiến trình backend trên máy nội bộ. Ngân sách RAM được đặt lại khi khởi động lại. Tách riêng bộ đếm SDK, công cụ nhập liệu hàng loạt và backend. Cache trong RAM có thời hạn. Lỗi vẫn tính một lượt thử, 429, 503 và timeout sẽ tạm ngừng gửi. Không tự thử lại từ giao diện.
- Với địa chỉ doanh nghiệp, hiển thị trạng thái `priority_review`, `manual_review`, `reject_candidate` cùng lý do. Hàm kiểm tra số nhà, tuyến, ngõ và ranh chỉ giúp chọn thứ tự rà soát. Khi thiếu mã địa bàn gốc, không tự xác nhận trụ sở.
- Chưa kiểm tra quyền của khóa thật với dịch vụ chỉ đường. Nếu chưa xác nhận được quyền dùng dịch vụ, giữ cấu hình ngoại tuyến. Không gán nhãn WeMap cho tuyến OSM.

## Checklist nghiệm thu giao diện

- Đổi lớp xã và POI, kiểm tra phân trang đầy đủ 14.729 POI và 9 danh mục trong bản dữ liệu tham chiếu.
- Chọn một địa chỉ có nhiều hồ sơ. Cửa sổ chi tiết hiển thị đủ mã doanh nghiệp tại điểm đó. Tắt lớp ước tính và thử tìm hồ sơ chỉ có tuyến đường.
- So sánh Cầu Giấy khi bật và tắt yêu cầu đủ bằng chứng. Giữ nguyên mã ngành và bán kính.
- Kiểm tra chỉ đường hai chiều ở phố một chiều. Trình bày được tên nguồn, phương tiện, khoảng cách, thời gian và lý do không có tuyến.
- Khi chưa bật dịch vụ, kiểm tra `GET /wemap/status` trước và sau các thao tác. Bộ đếm lượt đã dùng phải giữ nguyên. Không tra quota thật bằng cách gọi thử.

Nếu cần tích hợp phía server sau khi được cấp phép, các thiết lập trong [Settings](../backend/app/core/config.py) cho phép bật backend, chọn ngân sách và cấp khóa bí mật riêng. Không tái sử dụng khóa phía trình duyệt trong mã máy chủ. Cần bí mật vận hành riêng tối thiểu 24 ký tự, khác khóa WeMap, cấp qua tiêu đề `X-WeMap-Operator` từ máy chủ tin cậy. Giữ backend trong mạng nội bộ, dùng kết nối bảo mật. Không gửi bí mật này tới trình duyệt.
