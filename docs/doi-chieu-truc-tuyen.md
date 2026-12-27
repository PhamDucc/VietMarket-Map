# Đối chiếu trực tuyến quán cà phê

Nhóm không đi thực địa. Thay vào đó, mỗi quán được so với các nguồn độc lập trên mạng. Đây **không phải xác minh thực địa**: hai nguồn có thể cùng cũ, nên cột `pois.verified` giữ nguyên.

## Cách làm

- Hai nguồn "khớp" khi phần riêng của tên trùng nhau và cách nhau không quá 80 m.
- Nguồn: OpenStreetMap (bản trực tuyến 27/12/2026, có ngày sửa và ngày kiểm tra), Overture Maps (phần lớn từ trang Facebook của quán), website chính hãng qua AllThePlaces (12/12/2026).
- Trang Phân tích → Nhu cầu và giá hiện tỷ lệ của từng xã, phường. Chi tiết từng quán ở `data/processed/cafe_evidence.json`.

```sh
docker run --rm -v "$PWD:/w" python:3.12-slim python /w/tools/business/extra_fetch.py
docker compose exec backend python -m pipelines.cafe_evidence --apply
```

## Kết quả ngày 27/12/2026

| Quán từ OpenStreetMap | Hà Nội | Phường Cầu Giấy |
|---|---:|---:|
| Tổng số | 1.561 | 51 |
| Có tên | 1.277 | 49 |
| Nguồn khác ghi cùng tên trong 80 m | 464 (36%) | 20 (41%) |
| Có người kiểm tra trên OSM từ năm 2025 | 78 | 2 |
| Đã bị xóa khỏi OSM sau bản chụp 18/12/2026 | 5 | 1 |

Quán không có nguồn thứ hai chưa chắc đã đóng: quán nhỏ thường chỉ có ở một nơi. Tỷ lệ này đo mức được xác nhận chéo, không phải độ chính xác của OSM.

Với 6.040 điểm từ nguồn bổ sung trong gói dữ liệu của nhóm, 158 điểm có bằng chứng khác. Con số này thấp vì quán trùng tên hoàn toàn đã gộp vào OSM từ trước.

## Mẫu 30 quán ở phường Cầu Giấy

Mẫu ngẫu nhiên cố định, 15 quán OSM và 15 quán Overture. Những quán chưa có nguồn thứ hai được tra thêm bằng công cụ tìm kiếm.

| Kết quả | Số quán | Quán |
|---|---:|---|
| Khớp giữa OSM và Overture | 9 | Highlands và Starbucks ở Indochina Plaza (3 dòng), Aventus, Tam Hoa Trá, Joy Lab, The Cafein, Laika, Highlands Nguyễn Phong Sắc |
| Trang web ghi đúng địa chỉ | 2 | [Chill 'n Feel, 50 Trương Công Giai](https://mytour.vn/en/blog/bai-viet/top-12-spacious-cafes-in-hanoi-you-shouldn-t-miss-mytour.html); [Gemini, 347 Nguyễn Khang](https://mytour.vn/en/blog/bai-viet/explore-the-most-enchanting-coffee-and-bubble-tea-spots-with-scenic-views-on-nguyen-khang-street-hanoi.html) |
| Trang web ghi đúng phố, khác hoặc thiếu số nhà | 2 | [Loi's Purity, ngõ 10 Nguyễn Văn Huyên](https://mytour.vn/en/blog/bai-viet/top-10-most-scenic-cafes-on-nguyen-van-huyen-street-hanoi-mytour.html); [Royaltea Trần Quốc Hoàn](https://www.foody.vn/thuong-hieu/royal-tea) |
| Đã bị xóa khỏi OSM ngày 22/12/2026 | 1 | [AHA Cafe, gần ngõ 3 Thành Thái](https://www.openstreetmap.org/node/13110584901/history) |
| Chưa tìm thấy nguồn thứ hai | 16 | Các quán còn lại |

Vậy 13/30 quán có nguồn thứ hai. Trang web giới thiệu quán thường không ghi ngày, nên không chứng minh quán còn mở.
