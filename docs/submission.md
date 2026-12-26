# Bản nộp Hà Nội • WeMap SDK ngoại tuyến

Giải nén VietMarket-Hanoi.zip vào thư mục riêng. Mở Docker Desktop (Linux containers), dùng Compose v2 có --wait. Tại thư mục chứa compose.submit.yml chạy

```sh
docker compose -f compose.submit.yml up -d --build --wait
```

Lần dựng đầu cần Internet để tải image, gói Python và WeMap GL JS 0.0.4 từ npm. Trình cài đối chiếu SHA-256 của gói và trình duyệt kiểm tra SHA-384 của JS/CSS. Thư viện gốc được cài vào image trên máy, không đưa vào Git hay đóng gói lại trong ZIP. Bản nộp kèm HTMX 2.0.4 và giấy phép Zero-Clause BSD. Không cần API key. Dự án dùng PostGIS riêng, nạp 9 bước, giữ volume qua lần chạy và mở cổng 18080 chỉ trên máy này. Nếu đã chạy bản cũ cùng bộ dữ liệu, dùng đúng lệnh trên để cập nhật image và lớp mốc.

Sau khi cả ba dịch vụ Healthy, có thể ngắt Internet, giữ Docker chạy. Khởi động lại ngoại tuyến với `docker compose -f compose.submit.yml up -d --no-build --pull never --wait`. Dừng bằng `docker compose -f compose.submit.yml stop`. Nếu thiếu dữ liệu, xem `docker compose -f compose.submit.yml logs --tail 40 backend`. Không thay bộ nguồn PostGIS giữa chừng. Mỗi bộ nguồn khác cần tên dự án Compose mới. Giữ dữ liệu nội bộ và kiểm tra quyền từng nguồn trước khi chia sẻ.

## Demo và kiểm chứng

1. Mở [trang chính](http://127.0.0.1:18080/). Kiểm tra dòng **WeMap SDK · nền nội bộ**. Trang dùng đối tượng wemapgl.Map thật, kiểu nền JSON tại máy, dữ liệu GeoJSON và WebGL. Chuyển cấp Việt Nam, 34 tỉnh thành và 126 xã/phường Hà Nội. Tìm Cầu Giấy, chọn hiển thị ngõ, POI, vẽ vùng. Lớp đường chỉ tải theo vùng nhìn khi đủ mức thu phóng.
2. Mở DevTools, kiểm tra Network khi tải lại trang. JS và CSS WeMap lấy từ /static/vendor/ trên localhost. Xem `window.APP_CONFIG.offlineSdk`, `typeof window.wemapgl.Map` và `document.querySelector('#map canvas')`. Chế độ SVG dự phòng vẫn tra cứu được khi WebGL không hoạt động. Chế độ Online chỉ dùng trong bản phát triển có khóa riêng. Quyền nền trực tuyến chưa được xác nhận sau HTTP 403. Tìm địa chỉ và chỉ đường ô tô trực tuyến tắt ở chế độ offline.
3. Danh bạ gốc có 8.081 hồ sơ biểu diễn tại 4.214 vị trí. Chỉ 51 hồ sơ có cờ đã duyệt. [Lớp kết hợp](http://127.0.0.1:18080/?map=offline&companies=off&layer=coverage) lấy một mốc mỗi mã, gồm 553 đề xuất, tổng cộng 8.634 hồ sơ tại 4.345 cặp tọa độ. Không cộng hai lớp. [Xem riêng 249 mốc mới](http://127.0.0.1:18080/?map=offline&companies=off&layer=proximity). [Lớp kinh doanh](http://127.0.0.1:18080/?map=offline&companies=off&layer=outlets) có 67.599 quan sát tại 61.452 cặp tọa độ.
4. Mở [Nhu cầu và giá](http://127.0.0.1:18080/studio#demand), đọc ba giả thuyết khách hàng, giá và nguồn. Chọn Cầu Giấy, lọc tối đa 3 quán và trường trong 400 m. Mở PDF. Trong Studio, chọn hai địa bàn, lưu phương án trong Mặt bằng và xuất báo cáo. Không phát phiếu. Điểm sàng lọc chưa dự báo được lợi nhuận.

## Nguồn và độ tin cậy

- 65 mốc nội suy cần hai địa chỉ cùng tên đường, cùng ngõ nếu có, cùng chẵn lẻ, cùng địa bàn, chênh tối đa 12 số và cách nhau 5–90 m. Nếu có nguồn ngoài địa chỉ OSM, cả hai đầu và điểm nội suy phải cách hình học đường cùng tên tối đa 0,00035 độ. Phép nội suy thẳng có sai số, không xác nhận số nhà.
- 173 mốc đoạn đường dùng tên khớp trong địa giới, loại đoạn rời xa và giới hạn khoảng cách từ mốc đến các đỉnh đường còn lại trong phạm vi 400 m. Đây là giới hạn hình học, không đảm bảo khoảng cách từ mốc đến trụ sở.
- 11 mốc thôn/làng yêu cầu trùng nguyên tên có dấu, duy nhất trong địa bàn, tối đa 5 hồ sơ mới mỗi xã. Tất cả 249 mốc trên thuộc lớp đề xuất chưa xác minh. 180 đề xuất thay vị trí cũ tính riêng. Còn 10.834 hồ sơ chưa gán điểm trong 19.468 hồ sơ.
- © OpenStreetMap contributors, ODbL. Nguồn khác đi kèm từng bản ghi. Xem [phương pháp cà phê](coffee-study.md), [hướng dẫn](user-guide.md) và [mô hình kinh doanh](business-model.md).

## Kiểm thử

Với Chrome và môi trường Python có Playwright, chạy tại thư mục frontend `python -m tests.accept_offline_sdk --channel chrome`. Bài thử chặn kết nối ngoài localhost, kiểm tra đối tượng SDK, lớp doanh nghiệp, đường, POI, chuyển sang SVG và quay lại. Đối chiếu dữ liệu qua `docker compose -f compose.submit.yml exec backend python -m tests.accept_coverage`. Thay accept_coverage bằng accept_hanoi, accept_outlets, accept_expansion hoặc accept_coffee để kiểm tra các lớp còn lại.
