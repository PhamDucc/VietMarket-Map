# VietMarket Map · Bàn giao ba dịch vụ thị trường cho người 1

Xem [hướng dẫn tích hợp mới nhất](handoff-person-1.md) cho các thay đổi sau Anh/51, gồm xếp hạng theo bằng chứng và chế độ đi tới cửa hàng. Backend phục vụ ba thao tác liên tiếp. Người dùng chọn ngành và xã/phường, xem điểm gợi ý rồi bấm vào một điểm để tính vùng phục vụ. Ba API chạy trên dữ liệu cục bộ. Chúng không cần khóa WeMap, phiếu khảo sát hay kết nối Internet. Bản đồ nền WeMap SDK của frontend được cấu hình riêng.

## Chạy trên máy

Giải nén gói nội bộ `Du_lieu_nhap_backend_Ha_Noi.zip` vào gốc một bản dự án riêng. Cần có `data/raw/hanoi_network.npz` và `data/raw/hanoi_osm.json` cùng kỳ. Dùng ảnh Docker và thư viện đã có nếu chạy khi mất mạng.

Khi đã nạp đúng kỳ Hà Nội và đang ở migration 0010, chỉ bổ sung tệp mạng đường và dựng lại backend. Không cần nạp lại doanh nghiệp hay hạ migration.

```sh
docker compose up -d --build db backend
docker compose exec backend alembic upgrade head
```

Với DB mới, chờ dịch vụ DB sẵn sàng rồi chạy thêm hai lệnh sau cho ba dịch vụ. Để nạp cả danh bạ và các lớp doanh nghiệp, xem [quy trình đầy đủ](research-hanoi.md#tái-lập-và-nghiệm-thu).

```sh
docker compose exec backend python -m pipelines.admin --apply
docker compose exec backend python -m pipelines.hanoi_import
```

Mở [Swagger cục bộ](http://127.0.0.1:8000/docs). Các đường dẫn sau đều có tiền tố `/api/v1`. Dùng proxy cùng nguồn hiện tại của frontend. Chỉ gửi POST sau khi bấm **Phân tích**, hủy yêu cầu cũ khi người dùng đổi điểm, tránh tính lại theo từng sự kiện kéo bản đồ.

## 1. Khoảng trống thị trường

`GET /api/v1/market/gaps?category=cafe` trả bảng toàn thành phố. Thêm `&ward=00166` để lấy riêng Cầu Giấy, giữ chuẩn và thứ hạng toàn thành phố.

| Mã | Nhóm OSM | Mã | Nhóm OSM | Mã | Nhóm OSM |
| --- | --- | --- | --- | --- | --- |
| cafe | Cà phê và đồ uống | food | Nhà hàng | retail | Bán lẻ chọn lọc |
| finance | Ngân hàng | health | Y tế, nhà thuốc | market | Chợ |
| education | Giáo dục | office | Văn phòng | transit | Trạm giao thông |

* Bản đồ dùng thuộc tính `cafe_gap` có sẵn trong `/api/v1/regions`: phần chênh lệch dương, 0 khi đã bằng hoặc vượt mức chung, trống khi OSM chưa ghi quán nào (`confidence` khác `observed`).
* Nếu tự vẽ từ API này: nối `results[].geo_code` với mã xã dạng chuỗi 5 ký tự của lớp địa giới. Tô màu phân kỳ quanh 0. Để xám khi `eligible=false`. Không chuyển mã sang số.
* `observed` đếm POI ngành. `expected` bằng dân số phường nhân tổng POI ngành chia tổng dân số của nhóm đủ dữ liệu. `gap = expected - observed`. Chênh lệch dương cho biết mức cung ghi nhận thấp hơn chuẩn theo dân số. Đây là tín hiệu cần kiểm tra. Không quy đổi thành số cửa hàng nên mở.
* Tooltip gồm dân số, POI ngành, tổng POI, kỳ vọng, chênh lệch, hạng và `warnings`. Hiển thị `benchmark.rate_per_10k_residents`. Hạng 1 ứng với chênh lệch cao nhất. Đồng hạng cùng số. Thiếu dân số dương hoặc không có bất kỳ POI nào thì loại khỏi chuẩn. Không xếp khi ngành trống toàn bộ.
* Chỉ tính POI OSM thuộc chính xác một địa bàn. 14.723 trong 14.729 POI thỏa điều kiện. Với vòng tròn và vùng thời gian, phép đếm dựa trên vùng vẽ nên có thể gồm cả điểm nằm đúng trên ranh phường.

## 2. Gợi ý địa điểm

`POST /api/v1/market/recommendations` với JSON sau. Chỉ `ward` bắt buộc.

```json
{
  "ward": "00166",
  "category": "cafe",
  "radius_m": 400,
  "limit": 5,
  "spacing_m": 300,
  "weights": {"population": 40, "anchors": 25, "access": 15, "competition": 20}
}
```

* Mỗi ô lưới chọn một điểm trên đoạn đường đáp ứng bộ lọc trong phường. Kích thước ô tối thiểu 250 m, tăng theo kích thước địa bàn. Vùng so sánh là vòng tròn bán kính 200–1.000 m. Giới hạn 1–15 kết quả, cách nhau ít nhất 100–2.000 m theo thiết lập. `spacing_m` đo xấp xỉ theo mặt phẳng Hà Nội.
* Xét dân số ước tính, tổng POI giáo dục, văn phòng, chợ, y tế và bán lẻ trừ ngành đang xét, số mét đường phù hợp và số POI cùng nhóm. Đây là các chỉ báo gián tiếp. Bỏ điểm thiếu dân số, không có POI, diện tích phủ dưới 90% hoặc trên 101%. Không dùng lối vào ngõ hoặc địa chỉ doanh nghiệp ước tính để đếm đối thủ.
* Chuẩn hóa min–max từng chỉ báo trong nhóm đủ điều kiện, chỉ báo không thay đổi nhận 0,5. Đảo chiều cạnh tranh, nhân trọng số đã chuẩn hóa và cộng trên thang 100. Trọng số 0–100, tổng dương. Trường bỏ qua lấy mặc định. Không so điểm tuyệt đối giữa hai phường hay hai lần đổi tham số.
* Vẽ `results[].lng`, `lat` và `geometry` theo thứ tự kinh độ, vĩ độ. Hiện `rank`, `road`, `score`, `indicators` và `contributions`. Đường trống tên thì ghi “Đường chưa có tên”. `sparse_pois` là dưới 5 POI. `no_observed_competitor` có nghĩa chưa ghi nhận đối thủ trong OSM. Nếu `status=insufficient_comparison`, báo thiếu điểm so sánh. Các điểm gợi ý nằm trên tuyến, chưa xác nhận mặt bằng cho thuê.

## 3. Vùng phục vụ theo thời gian

`POST /api/v1/market/isochrones` với tâm gợi ý đầu tiên trong kịch bản mẫu Cầu Giấy.

```json
{"lng":105.8005255659929,"lat":21.02973757424123,"mode":"walk","minutes":[5,10,15]}
```

* `mode` nhận `walk` hoặc `motorbike`. Chọn một hoặc nhiều mốc 5, 10, 15 phút, không lặp. Đánh dấu `center` và `snapped` khi có độ lệch. Bán kính tìm đường là 100 m, cộng thời gian đi bộ từ tâm tới đường gần nhất.
* Vẽ `bands[].geometry` từ mốc lớn xuống nhỏ để vùng nhỏ nằm trên cùng. Chấp nhận Polygon và MultiPolygon có lỗ. Dùng `minutes`, `area_km2`, `road_length_m`, `population_estimate`, `area_coverage`, `counts[category]` cho bảng. Các vùng tích lũy, tuyệt đối không cộng ba hàng. Giữ giá trị thiếu ở trạng thái chưa có dữ liệu. Khi độ phủ dưới 1, hiển thị cảnh báo vùng có thể vượt ranh dữ liệu.
* Mặc định `direction=outbound` tính từ tâm đi ra. Chọn `direction=inbound` để đảo hướng chi phí và tính vùng có thể đi đến tâm. Cả hai sử dụng mạng có hướng theo mã nút OSM bằng Dijkstra. Đi bộ 5 km/h, bậc thang 3 km/h. Xe máy 10, 15 hoặc 20 km/h theo loại đường, giảm theo giới hạn số nếu thấp hơn. Xét một chiều, rào chắn và quyền đi lại theo thẻ đã lọc. Chưa mô hình hóa tắc đường, quan hệ cấm rẽ hay giới hạn theo giờ.
* Vùng hiển thị là tập ô 20 m chạm đoạn đường đến được, mở rộng một ô xung quanh để xấp xỉ mặt tiền. POI trong ô có thể ở bên kia hàng rào. Dân số ước tính theo phần diện tích giao từng xã và giả định dân cư phân bố đều. Không dùng làm hướng dẫn di chuyển thực tế.

## Đối chiếu bản Hà Nội

| Kiểm tra | Kết quả |
| --- | --- |
| Gap, nhóm cafe | 126 xã/phường, 1.561 POI, dân số tham chiếu 8.807.523 |
| Gợi ý cafe với thiết lập mặc định | 7.955 ứng viên, 4.501 đủ điều kiện, 630 kết quả sau khi lọc khoảng cách |
| Cầu Giấy | 76 ứng viên. Điểm đầu trên đường Nguyễn Khang, 61,2408 điểm, 3 POI cafe trong 400 m |
| Đi bộ từ điểm đầu Cầu Giấy | 2, 7, 31 POI cafe trong 5, 10, 15 phút |
| Xe máy từ cùng điểm | 48, 242, 433 POI cafe trong 5, 10, 15 phút |

`404` khi không tìm thấy mã phường yêu cầu. `422` khi tham số không hợp lệ, tâm ngoài Hà Nội, thiếu đường phù hợp hoặc ngành không có dữ liệu cho gợi ý. `503` ở vùng thời gian khi tệp mạng đường thiếu hoặc sai kỳ. Giữ các lớp khác khi một dịch vụ lỗi.

## Nguồn và tái tạo mạng đường

Bộ dữ liệu dùng ranh VN-2025, dân số `hn_plan` 2025 và © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0 qua Geofabrik, kỳ 18/12/2026. Ghi nguồn trên bản đồ. Không đưa tệp dữ liệu nội bộ, biến môi trường hay khóa vào Git.

Đã có sẵn đồ thị trong gói. Chỉ khi cần dựng lại, dùng môi trường Python 3.12 đã cài thư viện backend và `osmium`, chạy từ thư mục `backend` với PBF đúng kỳ. Tệp mạng có 1.113.131 đoạn, trong đó 1.112.155 đoạn cho đi bộ và 938.704 đoạn cho xe máy. Hai nhóm có phần giao nhau.

```sh
python -m pipelines.hanoi_network /path/to/vn-hanoi.osm.pbf --dir ../data/raw
```
