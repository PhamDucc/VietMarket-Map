"""Published aggregate order observations. Never allocate city averages to wards."""

from pipelines.beverage_sales import sales

RECEIPTS = "https://cdn.qandme.net/1775534099_Cafe_chain_trend_analyzed_by_receipt_collection_040526.pdf"


def transactions():
    return dict(
        sales=sales(),
        scope="Q&Me · Tháng 3/2026 · 200 nhóm khách tại 5 chuỗi, 40 nhóm mỗi chuỗi. Mẫu chia đều Hà Nội và TP.HCM, ngày thường và cuối tuần, 9–10 giờ và 19–20 giờ.",
        limits="Số liệu gộp hai thành phố. Giá trị hóa đơn tính cho cả nhóm, không phải giá một ly. Chênh lệch giữa hai loại đơn không chứng minh bán kèm làm tăng chi tiêu.",
        receipt_url=RECEIPTS + "#page=6",
        basket_url=RECEIPTS + "#page=11",
        baskets=[
            dict(label="Chỉ đồ uống", share_pct=77, mean_vnd=88000),
            dict(label="Đồ uống và đồ ăn", share_pct=18.5, mean_vnd=162000),
            dict(label="Chỉ đồ ăn", share_pct=4.5, mean_vnd=67000),
        ],
        per_guest_vnd=63000,
        promotion_pct=18,
        summary_url=RECEIPTS + "#page=9",
        delivery=[
            dict(
                period="Quý I/2022",
                publisher="VTV",
                url="https://vtv.vn/cong-nghe/tra-sua-van-la-do-uong-duoc-dat-hang-truc-tuyen-nhieu-nhat-20220429074758949.htm",
                findings="Trà sữa đứng đầu nhóm đồ uống. Nâu đá cũng có mặt trong danh sách đồ uống được đặt nhiều tại Hà Nội.",
            ),
            dict(
                period="6 tháng đầu 2023",
                publisher="Thanh Niên",
                url="https://thanhnien.vn/top-5-do-uong-tren-gojek-khien-thuc-khach-me-met-185230922141936989.htm",
                findings="Ba vị trí đầu tại Hà Nội lần lượt là trà sữa, trà trái cây và sữa chua trân châu cốt dừa.",
            ),
        ],
        delivery_limit="Xếp hạng lịch sử trên một ứng dụng, không cho biết thị phần hoặc số đơn hiện nay. Không cộng với mẫu hóa đơn tại quán.",
    )
