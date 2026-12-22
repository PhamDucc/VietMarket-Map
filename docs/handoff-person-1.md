# VietMarket Map Hà Nội · Bàn giao người 1

## Tích hợp Anh/73–81

Cập nhật mã từ `main`. Cơ sở dữ liệu vẫn ở migration 0010. Nếu đã có gói Anh/52–72, chỉ cần giải nén gói bổ sung vào thư mục gốc của dự án. Tệp mới là `data/exports/hanoi/ward_crosswalk.json`. Nếu cài mới, giải nén gói đầy đủ `VietMarket_Map_Nguoi_1_Anh73-81.zip` rồi [nạp dữ liệu Hà Nội](research-hanoi.md). Không đưa gói nội bộ, dữ liệu thô hoặc khóa lên Git.

Các đường dẫn API dưới đây dùng tiền tố `/api/v1`. Proxy frontend đã cho phép các thao tác đọc mới. Màn hình và các lớp bản đồ do người 1 tích hợp. Khi kiểm thử offline, để trống token bản đồ và tắt gọi WeMap ở backend. Trang có token có thể tự tải tài nguyên của SDK.

### 1. Địa bàn và danh bạ

1. Mở Hà Nội bằng `GET /regions?level=xa_phuong&parent=01`. Tách viền thành phố khỏi lớp tô màu cấp xã. Dùng `/roads` và `/companies/map` theo `bbox` khi thu phóng, phân trang bằng `limit` và `offset`. Tìm cả bốn loại đối tượng qua `/search/places?kind=all&q=Cau%20Giay`.
2. Tải `GET /companies/communes` khi mở bảng xã. Mỗi dòng trong `results` có `ward`, `name`, `examples`. Dùng `site_id` để mở hồ sơ. Giới hạn 5 mẫu mỗi xã, ưu tiên điểm địa chỉ. Tránh gọi lại khi rê bản đồ.
3. Với `basis=address_point`, tìm điểm bằng `/companies/map?q=<site_id>` theo đúng lớp được bật. Với `address_text` hoặc `historic_overlap`, chỉ hiện tên và địa chỉ trong danh sách. Có thể tô sáng vùng xã. Không ghim tâm xã hay tính các hồ sơ này vào số điểm.
4. Xem `GET /companies/address-context?site_id=<site_id>`. Đối chiếu `ward_code` và `text_ward`. Nếu `conflict=true`, hiển thị cả hai mã, để người dùng kiểm tra và giữ nguyên địa chỉ. Chỉ `has_address_point=true` mới có bằng chứng cấp điểm. Địa bàn cũ được gợi ý khi ranh cũ nằm từ 99% trong một đơn vị hiện hành và không phát hiện trùng tên, khác huyện trong dữ liệu đối chiếu. Đây là gợi ý từ dữ liệu mở.
5. Mở `GET /companies/industries?limit=50&offset=0` hoặc lọc `site_id`. Phân biệt `registration` (hồ sơ cùng mã), `name_keyword` (từ khóa), `keyword_conflict` và `conflict` (cần kiểm tra). `unknown` chỉ tính trong tổng hợp. Giữ ngành đăng ký gốc, không đếm đối thủ từ gợi ý này.
6. Đối chiếu với `GET /data/quality`. `by_unit_type` tách xã và phường. `active_sites` loại hồ sơ bị che trùng hoặc đã từ chối, không xác nhận doanh nghiệp còn kinh doanh. `active_missing_industry` cùng mẫu với thống kê gợi ý ngành.

**Mốc đối soát cho gói này** · 245 mẫu ở 55/75 xã, 46 xã đủ 5 mẫu. Có 14 mẫu từ lớp điểm, 33 từ tên xã hiện hành, 198 từ ranh cũ. Mẫu đã giới hạn và loại trùng nên khác tổng 16 hồ sơ có điểm ở 6 xã. Có 20 xã chưa đủ căn cứ để chọn mẫu. Tổng số hồ sơ có điểm toàn Hà Nội vẫn là 2.936. Có 11 gợi ý ngành theo mã đăng ký và 2.728 gợi ý bằng từ khóa. 124 tên có nhiều nhóm ngành tiềm năng.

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
| Xem lớp mở rộng | Thêm `extended=true` khi tìm. Khi vẽ dùng [các tier và phân trang](company-extension.md). | V là lớp đã duyệt. A/B tham khảo mặc định. C/I/E tùy chọn. Không vẽ R/N/Z thành trụ sở. |
| Kiểm tra xung đột | GET `/companies/enrichment?limit=50` | candidate và suggested_industry chỉ là gợi ý thẩm định. |
| Tra tên cũ | GET `/regions/aliases?q=bach%20khoa` | Cho chọn mã mới, kể cả khi chỉ có một gợi ý. |
| Tìm lối vào | GET `/regions/alley-entrances?site_id=...` | Tách biểu tượng lối vào, không cộng vào số điểm địa chỉ. |
| Dân số | GET `/regions/01/profile` | 8.807.523 người tham chiếu từ 126 xã/phường năm 2025. |

Mốc kiểm tra của gói nội bộ gồm 19.007 hồ sơ, 691 hồ sơ thiếu địa chỉ, 17.312 thiếu ngành. Bật sáu lớp địa chỉ được 2.936 hồ sơ, 1.316 vị trí, 52 địa bàn và 2 hồ sơ đã duyệt. Chưa có mẫu số để tính tỷ lệ bao phủ toàn Hà Nội.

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
