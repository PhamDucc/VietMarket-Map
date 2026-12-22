# Hà Nội · Quy trình thu thập, kiểm tra và bàn giao dữ liệu

Bản demo dùng [dữ liệu thứ cấp và đối chiếu OSM ngoại tuyến](research-hanoi.md). Bỏ qua mục tra cứu trực tuyến. Mã frontend do người 1 phụ trách. Xem thêm [hợp đồng API và xếp hạng](person-two.md). Tất cả lệnh PowerShell dưới đây bắt đầu từ gốc dự án. Công cụ danh bạ dùng Python 3.12 trở lên. Tệp dữ liệu, khóa, bộ nhớ đệm và kết quả duyệt chỉ lưu cục bộ.

## 1. Nạp bộ bản đồ

Giải nén gói `VietMarket_Ha_Noi_offline.zip` vào gốc dự án. Kiểm tra thư mục `data/raw` có `vn_34.geojson`, `hn_126_danso_2025.geojson`, `LICENSE_GIS.txt`, `hanoi_roads.jsonl.gz`, `hanoi_pois.jsonl.gz`, `hanoi_addresses.jsonl.gz`, `hanoi_landmarks.jsonl.gz` và `hanoi_osm.json`. Dùng cơ sở dữ liệu riêng cho bản trình diễn. Chờ dịch vụ sẵn sàng rồi chạy các bước nhập.

```powershell
docker compose up -d --build db backend
docker compose exec backend alembic upgrade head
docker compose exec backend python -m pipelines.admin
docker compose exec backend python -m pipelines.admin --apply
docker compose exec backend python -m pipelines.hanoi_import
Invoke-RestMethod http://localhost:8000/api/v1/regions/coverage
```

| Lớp | Kết quả đối chiếu trên gói mẫu |
| --- | --- |
| Hành chính | Việt Nam, 34 tỉnh/thành, Hà Nội mã 01, 51 phường và 75 xã. Giữ mã xã ở dạng chuỗi 5 ký tự. |
| Dân số | 8.807.523 người theo bộ tham chiếu sắp xếp năm 2025. Có số liệu cho 126 đơn vị. |
| Đường | 208.148 đối tượng đường OSM đã cắt theo ranh Hà Nội. Một đường có thể có nhiều đoạn và giao nhiều phường. |
| POI | 14.729 điểm thuộc các nhóm đang hỗ trợ. Cả 126 đơn vị đều có đường và POI trong đợt kiểm tra này. |
| Đối chiếu số nhà | 25.730 đối tượng OSM có thẻ số nhà và đường. Đây là dữ liệu tìm kiếm cục bộ. |

Độ phủ theo xã/phường chỉ cho biết có dữ liệu ở địa bàn đó. Ghi công [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright) trên lớp bản đồ và giữ tệp ghi công khi trao đổi nội bộ. Gói lấy node và way từ [Geofabrik Việt Nam](https://download.geofabrik.de/asia/vietnam.html) tại mốc 2026-12-18T21:21:19Z. Phạm vi chưa bao quát mọi ngõ, POI hay địa chỉ. Khi cần tạo lại, đặt tệp Vietnam PBF ở `data/raw/vietnam.osm.pbf` rồi chạy hai lệnh sau với uv trong thư mục backend. Chỉ bước trích xuất cần osmium.

```powershell
Push-Location backend
uv run --with osmium==4.4.0 python -m pipelines.hanoi_extract ../data/raw/vietnam.osm.pbf
uv run --with osmium==4.4.0 python -m pipelines.hanoi_addresses ../data/raw/vietnam.osm.pbf
uv run --with osmium==4.4.0 python -m pipelines.hanoi_landmarks ../data/raw/vietnam.osm.pbf
Pop-Location
```

Dùng cơ sở dữ liệu trống để tái tạo đúng một đợt. Nhập lại sẽ cập nhật theo mã, dữ liệu cũ không xuất hiện trong đợt mới có thể còn trong hệ thống.

## 2. Thu thập danh bạ công khai

[Cổng thông tin Hà Nội](https://hanoi.gov.vn/thong-tin-doanh-nghiep) cung cấp danh sách theo trang. Số dòng nguồn báo, số ID hồ sơ, số địa chỉ và số mã doanh nghiệp là bốn đại lượng khác nhau. Một ID có thể xuất hiện nhiều lần. Một pháp nhân có thể có nhiều cơ sở. Trạng thái hoạt động, mã và ngành thường nằm ở trang chi tiết. Dữ liệu công khai có thể dùng tên phường, quận cũ và thiếu cơ sở đang hoạt động.

```powershell
New-Item -ItemType Directory -Force data/raw/hanoi_live, data/exports/hanoi
Push-Location data/raw/hanoi_live
python ../../../tools/business/collect_hanoi.py --max-pages 2
Get-Content crawl_status.json
Pop-Location
```

Bỏ `--max-pages 2` để tiếp tục từ trang đã lưu tới cuối danh sách. Giữ nguyên `danh_ba.sqlite` khi chạy lại. Mỗi lần chỉ có một tiến trình ghi. Công cụ đọc [robots.txt](https://hanoi.gov.vn/robots.txt), nghỉ ít nhất 5,5 giây giữa hai yêu cầu, tạm lùi khi lỗi mạng và dừng khi bị từ chối. Tạo tệp rỗng `pause-crawl` trong thư mục chạy để dừng sau yêu cầu hiện tại. Đổi tên tệp đó trước khi chạy tiếp. Khi trạng thái là `listing_finished`, kiểm tra tổng và số ID trùng trước khi báo cáo. Hoàn tất danh sách vẫn có thể thiếu chi tiết.

Để bổ sung thông tin cho một nhóm, tạo tệp `priority.csv` có cột `site_id` lấy từ danh bạ. Chạy lại trong thư mục trên với `--priority priority.csv` sau khi tiến trình trước kết thúc. Công cụ chỉ đọc URL đã thấy ở nguồn và bỏ qua hồ sơ đã lấy chi tiết. Sau nhóm ưu tiên, việc quét trang sẽ tiếp tục nếu còn trang. Trường `details_fetched` theo dõi số trang chi tiết đã lấy. Một cách chọn nhóm ưu tiên là dùng bản sao của `doi_chieu_osm.csv` sau lần xuất đầu tiên. Đợt này chỉ truy cập các URL công khai của danh bạ. Xuất lại sau khi hoàn tất để cập nhật mã đăng ký, ngành, ngày đăng ký và tình trạng theo nguồn.

### Nguồn bổ sung trong khu công nghiệp

Tải phụ lục Excel ngày 03/04/2026 từ [Ban quản lý các khu công nghệ cao và khu công nghiệp Hà Nội](https://hhtip.hanoi.gov.vn/vi/du-lieu-mo/thong-tin-du-lieu-danh-sach-doanh-nghiep-hoat-dong-tai-cac-khu-cong-nghiep-thanh-pho-ha-noi-6.html) vào `data/raw/kcn-hn.xlsx`. Bộ chuyển đổi dành cho đúng bố cục này.

```powershell
python tools/business/industrial.py data/raw/kcn-hn.xlsx data/exports/hanoi/danh_ba_kcn.csv
```

Có 1.022 dòng trong 10 nhóm, 341 dòng có địa chỉ và 545 mã 10 chữ số khác nhau. Mã bị mất chữ số hoặc cột nghi lệch cần đối chiếu. Giữ trống địa chỉ thiếu, tránh dùng tâm khu công nghiệp.

## 3. Xuất bảng và đối chiếu ngoại tuyến

Nếu đã nhận thư mục `Doanh_nghiep_HN_live` và gói WeMap từ nhóm, sao chép **nội dung** thư mục vào `data/exports/hanoi`, đặt bản duyệt `da_duyet.geojson` bên trong rồi đi thẳng đến mục 5. Chỉ chạy lại công cụ xuất dưới đây khi có dữ liệu SQLite đang thu thập. Dùng thư mục xuất riêng để tránh ghi đè dữ liệu do nhóm hiệu chỉnh.

```powershell
python tools/business/directory_report.py data/raw/hanoi_live data/exports/hanoi --osm data/raw/hanoi_addresses.jsonl.gz --annex data/exports/hanoi/danh_ba_kcn.csv --landmarks data/raw/hanoi_landmarks.jsonl.gz
```

Bỏ `--annex` và đường dẫn của nó nếu chưa có phụ lục. Bỏ `--interval 90` để xuất một lần. Thêm `--approved data/exports/hanoi/da_duyet.geojson` khi đã có bản duyệt khớp với danh bạ. Chế độ theo dõi cập nhật khoảng 90 giây một lần, dừng sau khi nguồn ngừng hoạt động. Khi xem trong Excel, mở bản sao và nhập mã ở dạng văn bản để tránh khóa tệp hay mất số 0 đầu.

| Tệp | Cách dùng |
| --- | --- |
| `danh_ba_tong_hop.csv` | Gộp nguồn theo từng ID, giữ liên kết gốc. Cờ nghi trùng theo tên và địa chỉ, cờ cùng mã và địa chỉ. Chỉ dòng đã duyệt mới có tọa độ. |
| `tong_hop.json` | Các trường cấp đầu theo dõi cổng Hà Nội. `combined` tổng hợp cả phụ lục, số mã 10 chữ số, mã cơ sở và số dòng theo trạng thái. `last_wemap_attempts` chỉ là phiên cuối. |
| `doi_chieu_osm.csv`, `dia_chi_cho_duyet.geojson` | Các cặp hồ sơ và điểm OSM, cùng lớp xem trước gộp theo số hiệu OSM. Có thể có nhiều ID hồ sơ tại một tòa nhà. |
| `doanh_nghiep_cho_duyet.csv` | Từng hồ sơ còn chờ duyệt có điểm OSM, kèm tên, mã, trạng thái, ngành, hai đường dẫn nguồn. `lon_osm`, `lat_osm` và `ma_xa_osm` là dữ liệu tham khảo. `combined.pending_osm_sites`, `pending_osm_wards` và `pending_osm_parent_codes` đếm hồ sơ, địa bàn và mã 10 chữ số trong bảng này. |
| `ung_vien.csv`, `hang_doi_duyet.csv` | Kết quả WeMap đã lưu và lý do ưu tiên kiểm tra từng hồ sơ. Một địa chỉ có thể có nhiều kết quả. |

Mã số sai định dạng được giữ trong danh bạ nguồn, để trống và gắn cờ `kiem_tra_ma_so` trong bản tổng hợp. Ngày và trạng thái đăng ký phản ánh nội dung trang nguồn tại thời điểm truy cập. Các nhóm đã tải chi tiết được chọn vì có điểm tham khảo, do đó có thể thiên về các phố đã có địa chỉ số hóa.

Khi dùng --landmarks, bước ghép số nhà giữ cả ngõ và ngách, cho phép nhiều biểu diễn OSM cách nhau tối đa 25 m rồi kiểm tra ranh. Khi không đủ căn cứ ghép trực tiếp, hệ thống thử tên tòa nhà và đối chiếu đường nếu có. Ứng viên cần được duyệt riêng. Bước này xuất `uoc_tinh_noi_suy.csv`. Quy trình [bản đồ doanh nghiệp](company-map.md) xét riêng các điểm nội suy cho lớp I đang ẩn. Xem [phương pháp](research-hanoi.md).

## 4. Tùy chọn WeMap đã tắt trong đợt này

Đọc nhật ký sẵn có từ gốc repo bằng `python tools/business/wemap_usage.py data/raw/hanoi_live`. Lệnh này không dùng khóa, không kết nối mạng. `local_attempts_observed` đếm lần thử tại máy. `last_observation` chỉ ghi thông tin giới hạn mà nhà cung cấp có thể gửi kèm phản hồi. `account_quota_remaining=null` nghĩa là chưa xác định. Không dùng số này làm ngân sách gọi mới.

Không chạy bước này khi dựng demo. Bản ngoại tuyến dùng các kết quả đã lưu. Mục này chỉ mô tả quy trình cho một đợt khác có phê duyệt riêng.

Lớp nền WeMap SDK thuộc frontend. Công cụ này chỉ dùng [WeMap Search v2](https://docs.wemap.asia/api-docs/geocode/v2/search) để tra địa chỉ đã chọn. Xem lại quyền lưu và chia sẻ, mức phí và số lượt còn lại trước khi quyết định tra. Nạp dữ liệu, đọc báo cáo hoặc chạy kiểm thử không cần khóa.

1. Lọc từ `doi_chieu_osm.csv`, giữ các cột `site_id,ten,dia_chi,query,ma_xa_gis` và các cột `ma_so,loai_hinh,nguon` từ danh bạ. Mỗi ID một dòng. Kiểm tra số nhà, phường cũ, tên đường, tình trạng hoạt động và các dòng chung trụ sở. Lưu tệp `selected.csv` vào `data/raw/hanoi_live` dưới dạng UTF-8, giữ mã kiểu chuỗi.
2. Xem trước bằng lệnh ngoại tuyến trong thư mục đó. Lệnh ghi lại `ung_vien.csv` cục bộ. Bộ nhớ đệm nhận diện truy vấn đã xử lý theo địa chỉ chuẩn hóa, kể cả khi lần tra trước không tìm được kết quả.
3. Chỉ khi có hạn mức mới được chấp thuận, chạy lệnh có `--local-form` trong cùng thư mục. Truy cập địa chỉ 127.0.0.1 do công cụ in ra ngay trên máy đó, đặt lại số lượt cần dùng rồi nhập khóa vào ô ẩn. Biểu mẫu đóng sau một lần gửi hoặc 20 phút. Không ghi khóa trong lệnh, chat, file dữ liệu hay Git.

```powershell
Push-Location data/raw/hanoi_live
python ../../../tools/business/toa_do.py selected.csv
Pop-Location
```

Lệnh trực tuyến tùy chọn cho **phiên mới** được tách riêng. Không chạy khi chỉ cần dựng bản trình diễn.

```powershell
Push-Location data/raw/hanoi_live
python ../../../tools/business/wemap_batch.py --selection selected.csv --local-form
Pop-Location
```

Mỗi địa chỉ duy nhất có thể phục vụ nhiều hồ sơ. Đếm lượt trước khi gửi, dừng khi đạt trần hoặc gặp lỗi. Công cụ dừng khi thấy bộ đếm còn 0 và xử lý thời gian chờ khi gặp 429 hoặc khi 503 có `Retry-After`. Tạo tệp `pause-wemap` trong thư mục chạy để dừng trước lượt tiếp theo. Không tự chạy lại sau lỗi. Giữ nguyên `tra_cuu.sqlite` để tái sử dụng kết quả được phép lưu.

4. Kiểm tra phản hồi qua `ung_vien.csv`, đối chiếu địa chỉ, số nhà, ranh giới, tên cơ sở hoặc nguồn thứ hai. Ghi `site_id,ung_vien,bang_chung` vào `duyet.csv` trong thư mục phiên tra. Mỗi hồ sơ duyệt tối đa một điểm. Loại kết quả chỉ về tâm đường, phường hoặc cửa ngõ khác số nhà. Kiểm tra mã số trong hồ sơ và kết quả đầu ra còn khớp.
5. Từ `data/raw/hanoi_live`, chạy `python ../../../tools/business/toa_do.py --publish duyet.csv` để tạo bản duyệt. Lưu bản duyệt làm đầu vào riêng cho bước xuất và nhập. Giữ bằng chứng, thời điểm tra và ghi công.

Trong lượt thử nội bộ, hai phiên đã gửi tổng cộng 5 yêu cầu, gồm 1 phản hồi HTTP 503. Phiên sau giới hạn 3 yêu cầu cho 3 địa chỉ, đại diện 9 ID hồ sơ và 7 mã doanh nghiệp. Duyệt 2 địa chỉ đăng ký sau đối chiếu. 5 mã ở cùng một địa chỉ chưa có kết quả đủ chính xác. Không suy ra số lượt bị trừ, quy mô thị trường hay tỷ lệ chính xác của toàn thành phố từ lượt thử này.

## 5. Nạp kết quả vào PostGIS và nối frontend

Dùng các tệp cùng lần xuất, tránh đọc giữa lúc cập nhật. Sao chép một bộ cố định vào thư mục nhập nếu worker còn chạy. Các lệnh dưới đây giả sử thư mục nhập là `data/exports/hanoi`. Bỏ `--approved` và đường dẫn của nó khi chưa duyệt. Với danh bạ riêng, có thể chạy từng tệp qua `pipelines.companies` thay cho bản tổng hợp. Dữ liệu cột tọa độ trong CSV tự nó không cấp trạng thái xác minh.

```powershell
docker compose exec backend python -m pipelines.companies /data/exports/hanoi/danh_ba_tong_hop.csv
docker compose exec backend python -m pipelines.companies /data/exports/hanoi/danh_ba_tong_hop.csv --approved /data/exports/hanoi/da_duyet.geojson --apply
docker compose exec backend python -m pipelines.candidates osm /data/exports/hanoi/doi_chieu_osm.csv
docker compose exec backend python -m pipelines.candidates wemap /data/exports/hanoi/ung_vien.csv
Invoke-RestMethod http://localhost:8000/api/v1/companies/coverage
```

| GET, tiền tố `/api/v1` | Hiển thị |
| --- | --- |
| `/companies?review=verified` | Điểm địa chỉ đã duyệt theo thứ tự [kinh độ, vĩ độ]. Hiển thị review và attribution. Chỉ xem bằng chứng trong tệp nội bộ có quyền truy cập. Địa chỉ đăng ký chưa xác nhận cửa hàng đang mở. |
| `/companies?q=...` | Danh sách cả hồ sơ chưa gán vị trí. Hình học có thể là null. |
| `/companies/candidates?provider=osm` | Lớp tham khảo tắt mặc định. Có thể đổi provider thành `wemap`. Lọc bằng `site_id`, `ward`, `bbox`. Nhóm theo nhà cung cấp và mã điểm khi hiển thị. |
| `/companies/coverage` | Tổng số hồ sơ, số mã 10 chữ số riêng biệt, số địa chỉ và số điểm được duyệt trên tập đã nạp. |
| `/regions/coverage` | So sánh độ phủ của từng lớp trong 126 xã/phường. |

API ứng viên trả mỗi cặp hồ sơ và điểm. Một địa chỉ có thể có nhiều cặp. Khi cùng mã đăng ký và cùng địa chỉ chuẩn hóa đã có điểm được duyệt, ẩn đề xuất lặp. Mỗi lần sửa định danh phải kiểm tra lại bằng chứng. Tuyệt đối không lấy số điểm chờ duyệt làm số cơ sở trong báo cáo xếp hạng.

Dùng GET /api/v1/scoring/secondary và POST /api/v1/locations/analyze theo [báo cáo phân tích](research-hanoi.md). Đối chiếu giá thuê, thực đơn và giờ mở cửa từ nguồn công khai. POI có thể đã đổi ngành. Chưa có số liệu quan sát lưu lượng hoặc nhu cầu cụ thể ở từng vị trí.
