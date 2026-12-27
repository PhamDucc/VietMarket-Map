# VietMarket Map Hà Nội · Kết quả tuần 1–5

Xem [hướng dẫn cho người 1](market-services.md) để tích hợp ba API mới về khoảng trống thị trường, gợi ý địa điểm và vùng phục vụ theo thời gian.

**Câu hỏi kinh doanh** — Giữa hai cụm ở Cầu Giấy, khu vực nào đáng xem xét trước cho quầy đồ uống mang đi? Phân tích dùng dữ liệu thứ cấp. Nhóm chưa đo lượng khách, thời gian chờ, mức chi hay ý định mua ở hai cụm.

## Tuần 1 · Phạm vi và nguồn

Người dùng chính là nhóm phát triển điểm bán. Họ có thể tra địa bàn, sàng lọc khu vực, so sánh điểm và kiểm tra nguồn trước khi bỏ chi phí tìm mặt bằng. Mô hình thương mại dự kiến là thu phí báo cáo theo khu vực hoặc thuê bao cập nhật chỉ tiêu. Cần xác định quyền khai thác thương mại của từng nguồn trước khi cung cấp ra ngoài. Bản hiện tại phục vụ nghiên cứu nội bộ.

* Dùng [Vietnamese Provinces Database 5.2.0](https://github.com/thanglequoc/vietnamese-provinces-database/releases/tag/v5.2.0) cho hình học cộng đồng và [danh mục đơn vị hành chính](https://xaydungchinhsach.chinhphu.vn/bang-danh-muc-va-ma-so-cua-34-tinh-thanh-moi-cac-don-vi-hanh-chinh-cap-xa-moi-11925070418263625.htm) để kiểm tra mã. Giữ ghi công trong LICENSE_GIS.txt. Không dùng hình học này đo địa chính.
* [Đề án sắp xếp 2025](https://cdn.thuvienphapluat.vn/uploads/DanLuat-BanAn/2025/3/danh-muc-dvhc-du-kien.pdf) cung cấp dân số tham chiếu. Chia cho diện tích PostGIS tính theo km². Trong vùng vẽ, lấy tỷ lệ diện tích giao từng xã nhân dân số, với giả định phân bố đều.
* [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright) qua Geofabrik, trích ngày 18/12/2026 UTC, gồm node và way. Ghi công khi hiển thị. Tệp trích dẫn xuất giữ thông tin giấy phép. Phạm vi đóng góp của cộng đồng khác nhau giữa địa bàn.
* [Cổng Hà Nội](https://hanoi.gov.vn/thong-tin-doanh-nghiep) và [danh sách khu công nghiệp của HHTIP](https://hhtip.hanoi.gov.vn/vi/du-lieu-mo/thong-tin-du-lieu-danh-sach-doanh-nghiep-hoat-dong-tai-cac-khu-cong-nghiep-thanh-pho-ha-noi-6.html) cung cấp hồ sơ công khai. Ngày lấy và ngày công bố giữ theo từng nguồn. Chưa xác lập quyền tái phân phối toàn bộ danh bạ hay phản hồi WeMap. Gói dữ liệu lưu nội bộ, không đưa vào Git.
* SDK WeMap thuộc giao diện. Geocoding là tác vụ tách riêng và đang tắt. Không có bước nhập khóa trong quy trình dưới đây. Không sao chép khóa vào tệp bàn giao.

## Tuần 2 · Kết quả GIS

| Lớp | Kết quả | Đối soát |
|---|---|---|
| Việt Nam | Lớp VN và 34 tỉnh, thành phố | Hà Nội có mã 01 |
| Hà Nội | 51 phường, 75 xã và 8.807.523 người tham chiếu | Mã 5 chữ số. Cầu Giấy là 00166 |
| Đường | 208.148 đoạn, tổng 33.694,21 km | Cắt theo xã được 33.519,24 km. 4.452 đoạn giao nhiều đơn vị. 890 đoạn không giao đơn vị nào |
| Điểm dịch vụ | 14.729 điểm, gồm 1.561 điểm nhóm cafe | 6 điểm ngoài hoặc trên ranh xã. Mỗi xã có điểm nhưng có thể thiếu từng loại |
| Đối chiếu | ma_tran_126.csv, kiem_tra_ranh.json, poi_can_doi_chieu.csv | Có 7 cặp điểm cà phê cùng tên cách nhau tối đa 20 m cần phân biệt |

Khoảng 174,97 km chưa phân bổ gồm cả đoạn nằm một phần ngoài bộ ranh xã. Không ép phần dư vào xã gần nhất. Không có đoạn nào có tổng chiều dài cắt vượt chiều dài gốc quá 20 cm. POI gốc giữ mã OSM để nhập lại. Khi sàng lọc, gom cụm điểm cùng tên sau khi bỏ khoảng trắng hai đầu và chuyển chữ thường, cùng loại, cùng xã bằng DBSCAN trong hệ mét EPSG:32648, ngưỡng 20 m. Trạm giao thông khác mã và điểm không tên giữ riêng. Quán trong nhóm cafe là tín hiệu cạnh tranh. Chưa có bằng chứng tất cả đều đang mở hoặc có bán mang đi.

## Tuần 3 · Doanh nghiệp và nhu cầu

Đã đọc 2.300 trang danh bạ. Nguồn báo 22.991 dòng, lưu 17.985 mã hồ sơ khác nhau. Chênh 5.006 dòng, chưa thể kết luận toàn bộ là bản trùng. Cộng 1.022 hồ sơ phụ lục được 19.007 bản ghi và 15.602 địa chỉ chuẩn hóa có nội dung. Không dùng số bản ghi để suy ra tổng pháp nhân Hà Nội. Đợt lấy chi tiết ưu tiên một phần danh sách. Xem details_fetched và distinct_parent_codes trong tong_hop.json và mục combined.

Hai địa chỉ đăng ký đã duyệt từ kết quả WeMap có sẵn. Một kết quả cho 144 Đội Cấn bị loại do sai địa chỉ. Bản đồ chính dùng [lớp V, A, B](company-map.md). Chỉ V có `verified=true`. Đối tượng OSM có thể là tòa nhà chung của nhiều doanh nghiệp. Lớp chờ duyệt dùng method để phân biệt số nhà, nhiều biểu diễn gần nhau trong phạm vi 25 m và tên tòa nhà. Bảng tổng hợp ghi trạng thái từng hồ sơ. Tách riêng các trường hợp sau.

* uoc_tinh_noi_suy.csv ghi ước tính theo hai số nhà cùng chẵn lẻ trên cùng đường, cách nhau tối đa 10 số và 120 m, ba điểm cùng mã xã. Không đưa vào danh bạ đã duyệt.
* tuyen_tham_chieu.csv lưu các mã way trùng tên đường. ngo_tham_chieu.geojson chỉ có tuyến ngõ liên tục, đơn, không khép kín, dài tối đa 250 m. Không thay số nhà bằng trung điểm.
* ten_cu_tham_khao.csv lưu tên cũ, quận huyện, mã xã gợi ý, phiên bản và số hồ sơ làm căn cứ. Các cặp suy ra từ điểm đã duyệt hoặc chờ duyệt đều cần đối chiếu. Không tự động đổi mã khi tra cứu.
* Gắn POI bằng tệp có cột site_id,site_name,osm_id,poi_name,evidence và lệnh python -m pipelines.poi_links links.csv. Chỉ ghép khi có bằng chứng, đúng tên và mã của hai bên, địa chỉ đã duyệt và cách nhau tối đa 50 m. Không tự ghép theo khoảng cách. Danh sách đối thủ đếm theo POI. Các công ty cùng tòa nhà vẫn giữ hồ sơ riêng.

Theo [iPOS.vn và Nestlé Professional, nửa đầu năm 2026](https://ipos.vn/ipos-vn-va-nestle-professional-cong-bo-bao-cao-thi-truong-kinh-doanh-am-thuc-tai-viet-nam-6-thang-dau-nam-2026/), nhóm chi 36.000–70.000 đồng cho đồ uống chiếm 61,78% trong báo cáo toàn quốc, nhóm dưới 35.000 đồng chiếm 29,44%. Số này khác mốc 52,3% đang dùng trong hệ thống vì hai báo cáo đo hai thứ khác nhau, xem [customer-study.md](customer-study.md#căn-cứ-về-giá-và-trải-nghiệm). Đây là bối cảnh để so sánh mức giá trên thực đơn công khai. Chưa có tỷ lệ riêng cho Cầu Giấy. Giả thuyết cho khách văn phòng là cần mua nhanh gần nơi làm việc. Giả thuyết cho người học là cần giá dễ tiếp cận. Có thể kiểm tra khả năng đáp ứng bằng thực đơn, giờ mở cửa và kênh đặt trước công khai. Không tạo phiếu giả.

## Tuần 4 · Sàng lọc và độ nhạy

Nguồn 2025 cho dân cư và ảnh chụp OSM 2026 cho hạ tầng được ghi riêng. Tính từng chỉ tiêu trên km² rồi chuẩn hóa min–max trong cùng tập đủ điều kiện, giá trị giống nhau nhận 50. Đảo chiều mật độ đối thủ. Chia tổng đóng góp cho tổng trọng số. Bỏ doanh nghiệp cho mọi địa bàn vì mới có hai địa chỉ duyệt. Với chỉ tiêu OSM chưa ghi nhận điểm, không suy ra không có dịch vụ. Có 71/126 địa bàn đủ điều kiện và 55 địa bàn thiếu quan sát nhóm cafe.

| Địa bàn | Điểm cơ sở | Hạng khi trọng số cạnh tranh bằng 5 | Bằng 15 | Bằng 25 |
|---|---:|---:|---:|---:|
| Tương Mai | 78,99 | 3 | 1 | 1 |
| Văn Miếu - Quốc Tử Giám | 78,47 | 2 | 2 | 2 |
| Bạch Mai | 77,74 | 4 | 3 | 3 |
| Cầu Giấy | 61,57 | 15 | 15 | 14 |

Giữ trọng số dân cư 30, đường phù hợp đi bộ 20 và trường, chợ, trạm 15. Các mức trên là trọng số tương đối. Khi chỉ chọn hai xã, điểm và hạng vẫn dựa trên toàn tập đủ điều kiện. Kết quả dùng để thu hẹp lựa chọn, chưa dự báo doanh thu.

## Tuần 5 · So sánh hai vị trí

| Tâm WGS84 theo kinh độ, vĩ độ | Bán kính | Quán | Giáo dục | Văn phòng | Trạm | Dân số ước tính |
|---|---:|---:|---:|---:|---:|---:|
| A · Đại học Quốc gia Hà Nội (105.781890, 21.038810) | 400 m | 19 | 14 | 22 | 8 | 8.568 |
| A | 800 m | 43 | 27 | 92 | 21 | 35.251 |
| B · Khu vực MobiFone (105.789332, 21.023397) | 400 m | 2 | 3 | 12 | 6 | 9.474 |
| B | 800 m | 12 | 12 | 30 | 23 | 37.872 |

Các tâm là mốc so sánh OSM way/1582527687 và way/339940204. API bán kính đếm đối tượng OSM theo khoảng cách thẳng, có thể có nhiều điểm thuộc cùng một trường. Không cộng hai vòng. Quán gần tâm A nhất cách khoảng 62 m và tâm B khoảng 184 m.

**Đề xuất** — Ưu tiên xem xét B cho quầy mang đi vì vẫn có 12 văn phòng trong 400 m và ít quán ghi nhận hơn ở cả hai bán kính. A có cụm giáo dục và văn phòng dày hơn, phù hợp khi ưu tiên tiếp cận nhiều điểm hút khách. Nếu nguồn công khai cho thấy B có nhiều quán chưa cập nhật hoặc tiền thuê quá cao thì cần xem lại lợi thế này.

## Tái lập và nghiệm thu

Giải nén `VietMarket_Map_Ha_Noi_Anh104-108.zip` vào thư mục gốc dự án. Với các gói cũ, bỏ qua lệnh nạp lớp tùy chọn có tệp nguồn bị thiếu. Chỉ tạo mốc tham khảo sau khi đã nạp đủ dữ liệu Anh/103 hoặc mới hơn. Xem [hướng dẫn cập nhật và nghiệm thu](handoff-person-1.md). Dùng cơ sở dữ liệu mới dành riêng cho demo. Chờ db sẵn sàng.

```sh
docker compose up -d --build db backend
docker compose exec backend alembic upgrade head
docker compose exec backend python -m pipelines.admin --apply
docker compose exec backend python -m pipelines.hanoi_import
docker compose exec backend python -m pipelines.companies /data/exports/hanoi/danh_ba_tong_hop.csv --approved /data/exports/hanoi/da_duyet.geojson --apply
docker compose exec backend python -m pipelines.candidates osm /data/exports/hanoi/doi_chieu_osm.csv --replace-sites
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_map.jsonl.gz --apply
docker compose exec backend python -m pipelines.company_map /data/exports/hanoi/company_extension.jsonl.gz --extension --apply
docker compose exec backend python -m pipelines.company_guides /data/exports/hanoi/company_guides.jsonl.gz --apply
docker compose exec backend python -m pipelines.company_references --apply
docker compose exec backend python -m pipelines.secondary
docker compose exec backend python -m pipelines.cau_giay_grid /data/exports/hanoi
docker compose exec backend python -m pipelines.coverage_audit /data/exports/hanoi
```

Để tạo lại lớp chờ duyệt từ cơ sở thu thập nội bộ, dùng các lệnh sau tại gốc dự án. SQLite nội bộ không nằm trong gói. Gói đã có các đầu ra. Chỉ thay thế ứng viên theo nhà cung cấp và những mã có mặt trong lô mới. Dựng lại trên cơ sở trống khi thay toàn bộ đợt.

```sh
python tools/business/directory_report.py data/raw/hanoi_live data/exports/hanoi --osm data/raw/hanoi_addresses.jsonl.gz --landmarks data/raw/hanoi_landmarks.jsonl.gz --annex data/exports/hanoi/danh_ba_kcn.csv --approved data/exports/hanoi/da_duyet.geojson
python tools/business/road_evidence.py data/exports/hanoi data/raw/hanoi_roads.jsonl.gz
docker compose exec backend python -m pipelines.alley_guides /data/exports/hanoi
```

Kiểm thử bằng PostGIS 16-3.4 tách riêng, Alembic và API cục bộ. Xem [ví dụ JSON dùng dữ liệu thử](api-examples.json) và [hợp đồng giao diện](person-two.md). Khi mất mạng dùng video, slide, bảng xếp hạng và phản hồi JSON cục bộ. Phần SDK trực tiếp, đổi nền và thao tác giao diện do người 1 kiểm tra. Đợt này không gọi WeMap mới.
