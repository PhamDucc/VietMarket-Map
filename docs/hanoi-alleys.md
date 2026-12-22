# Hà Nội · Ngõ, lối vào và địa chỉ ước tính

**Chỉ dùng lối vào để định hướng.** Trên màn hình WeMap SDK, đặt công tắc “Lối vào ngõ” riêng với công tắc “E · Ước tính mở rộng”. Tắt cả hai mặc định. Giữ biểu tượng và chú giải khác nhau để người dùng không hiểu lối vào là trụ sở. Xem [cách nạp E và truy vấn](company-extension.md).

## Kết quả trên 19.007 hồ sơ

| Nhóm theo mã hồ sơ | Số hồ sơ | Cách dùng |
| --- | ---: | --- |
| Đã gắn nhãn ngõ trong lớp R gốc | 2.731 | Tập đầu vào. Có 25 trường hợp tên phố chứa “Kiệt” cần loại khi suy luận ngõ. |
| Đã có điểm E ở đợt trước | 8 | Giữ nguyên kết quả cũ. |
| Thêm điểm E đợt này | 83 | 75 tọa độ mới, tất cả chờ kiểm chứng. |
| Có lối vào tham khảo | 2.075 | 1.274 đối tượng theo cặp tên ngõ và tọa độ, tại 1.258 vị trí. Có 84 hồ sơ đồng thời có E. |
| Có lối vào, chưa có điểm E | 1.991 | Tìm theo tên hoặc mã hồ sơ để xem lối vào và đường. |
| Chưa có lối vào hoặc E | 649 | Chỉ xem tuyến gốc. Nhóm này bao gồm các tên phố nhận nhầm. |

Ba nhóm loại trừ nhau là 91 hồ sơ có E, 1.991 hồ sơ chỉ có mốc lối vào, và 649 hồ sơ còn lại. Khi bật E, số hồ sơ có điểm địa chỉ tăng từ 2.853 lên 2.936. Tổng số hồ sơ có thông tin không gian vẫn là 11.537 vì 83 hồ sơ đã có tuyến. Vẫn chỉ có 2 hồ sơ thuộc V. Dùng mã hồ sơ để đếm. Nhiều hồ sơ có thể cùng một địa chỉ hoặc cùng doanh nghiệp.

## Giao diện và dữ liệu

1. Dùng lớp E qua API cùng các lớp địa chỉ. Gắn nhãn “Vị trí ước tính dọc ngõ” cho hai phương pháp nội suy. Hiển thị `properties.label`, `method`, `reason`, `span_m` và nguồn. `span_m` là khoảng giữa hai mốc. Không dùng nó làm bán kính sai số.
2. Nạp riêng tệp nội bộ `Loi_vao_ngo.geojson` dưới dạng nguồn GeoJSON với tọa độ WGS84 theo thứ tự kinh độ, vĩ độ. Dùng `precision=alley_entrance_only`, `verified=false`. Bấm vào mốc để xem `label` và `site_count`. Tra `site_ids` trong danh bạ để mở danh sách. Một số hồ sơ chỉ có tuyến sẽ không xuất hiện trong API lớp điểm.
3. Khi đã có E, ưu tiên E trong kết quả địa chỉ. Gộp các mốc trùng vị trí khi thu nhỏ. `ward_code` của lối vào mô tả phường chứa giao điểm. Hai đường giao nhau trên hình học 2D chưa đủ chứng minh có thể đi thông, đi xe máy hoặc giao hàng.
4. Loại lối vào khỏi mật độ doanh nghiệp, chấm điểm thị trường và đếm đối thủ. Không ghi các điểm E vào bảng vị trí đã xác minh. Dữ liệu trong gói chỉ dùng nội bộ, tránh công khai danh bạ trong tệp tĩnh của frontend.

## Điều kiện và kiểm thử

Thuật toán dùng số nhà rõ ràng, giữ cấp ngõ và ngách, loại dải số mơ hồ, yêu cầu ranh cũ duy nhất. Với ngõ phân nhánh, chỉ xét đoạn từ giao duy nhất với đường mẹ đến chỗ rẽ đầu tiên. Các biểu diễn cùng một số nhà phải nhất quán về phường hiện tại và gần đúng tuyến. Đoạn nội suy phải nằm trọn trong cả hai ranh. Thuật toán ưu tiên cùng chẵn lẻ và không ngoại suy ra ngoài hai mốc. Một giao ngách đánh số là mốc tham khảo và có thể lệch so với số nhà.

Thử giấu từng số nhà OSM, bỏ cả mốc ngách trùng số, rồi so kết quả với vị trí OSM đã giấu. Trong 255 trường hợp tính được, sai số trung vị là 7,1 m và 96,5% cách mốc tối đa 50 m. Mẫu này thiên về các ngõ có nhiều số nhà. Riêng cách dùng đầu ngõ với giao ngách chỉ có một trường hợp đối chiếu. Chưa có căn cứ suy rộng các tỷ lệ đó cho 83 hồ sơ mới.

Sau khi tạo lớp cơ sở, chạy từ gốc repo với tệp cùng kỳ. Chọn đường dẫn mới cho tệp lối vào. Tệp E được tạo lại đầy đủ trước khi nhập vào backend đã nâng lên migration 0010.

```sh
python tools/business/company_extension.py data/exports/hanoi data/raw data/exports/hanoi/company_extension.jsonl.gz
python tools/business/alley_points.py data/exports/hanoi/company_map.jsonl.gz data/raw Loi_vao_ngo.geojson
python -m unittest discover -s tools/business -p "test*.py"
```

Hạ migration từ 0010 về 0009 sẽ xóa các dòng E thuộc ba phương pháp ngõ mới. Giữ bản xuất đầy đủ để nạp lại sau khi nâng cấp.

## Dịch vụ đề xuất cho giai đoạn sau

| Ưu tiên | Dịch vụ | Đầu vào và kết quả |
| --- | --- | --- |
| 1 | Vùng phục vụ theo thời gian | Dựng mạng đường OSM có chiều và quyền đi lại. So sánh dân số ước tính, POI và đối thủ tiếp cận được trong 5, 10, 15 phút đi bộ hoặc xe máy. |
| 2 | Tìm khoảng trống thị trường | Chọn ngành, so sánh mật độ dịch vụ với dân số trong vùng phục vụ. Hiện độ phủ dữ liệu và giải thích từng thành phần của điểm. |
| 3 | Phân tích nhu cầu từ giao dịch | Nhập số đơn và doanh thu đã tổng hợp theo ô và khung giờ, ẩn ô quá ít mẫu. So sánh với mức cung mà không cần khảo sát. |
| 4 | Lưu phương án và cảnh báo | Lưu vùng, trọng số, danh sách đối thủ. Báo thay đổi sau mỗi lần cập nhật nguồn có phiên bản. |
| 5 | Hàng đợi kiểm chứng địa chỉ | Xếp theo số hồ sơ dùng chung địa chỉ và độ mơ hồ. Kiểm tra bộ nhớ đệm, giới hạn lượt, ghi nhận lỗi và chờ duyệt khi hai nguồn mâu thuẫn. |
| 6 | Tìm kiếm địa chỉ và chỉ đường | Kiểm tra quyền sử dụng và hạn mức [WeMap](https://wemap.vn/) trước khi bật. Chỉ gửi yêu cầu khi người dùng chọn chức năng phù hợp. |

Dân số và mật độ POI chỉ cho biết nhu cầu tiềm năng. Dữ liệu bán hàng có thể kiểm tra giả thuyết về nhu cầu thực trong phạm vi cửa hàng đã quan sát.

Nguồn hình học © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. Ranh giới VPD 5.2.0.
