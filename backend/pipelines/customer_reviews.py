"""Manual transcription of public venue-level scores. No review text/user identifiers."""

from statistics import mean

ASPECTS = ("Vị trí", "Giá cả", "Chất lượng", "Phục vụ", "Không gian")
# Comments shown by Foody are not a per-attribute rating denominator.
VENUES = (
    ("Café Giảng · Nguyễn Hữu Huân", "giang-cafe/binh-luan-6657768", 505, (7.1, 7.6, 8.1, 7.2, 7.1)),
    ("The Coffee House · Xuân Thủy", "the-coffee-house-xuan-thuy/binh-luan", 34, (7.6, 7.2, 8.2, 8, 7.9)),
    ("Cộng · Cầu Gỗ", "cong-caphe-cau-go/binh-luan", 21, (8.5, 7.2, 7.8, 7.2, 7.4)),
    ("Cộng · Lý Thường Kiệt", "cong-caphe-ly-thuong-kiet/binh-luan", 25, (7.7, 7, 7.3, 7.4, 7.9)),
    ("Cộng · Trần Huy Liệu", "cong-ca-phe-tran-huy-lieu/binh-luan", 32, (7.5, 6.4, 7.4, 7.1, 7.9)),
    ("Cộng · Nguyễn Hữu Huân", "cong-caphe-nguyen-huu-huan/binh-luan", 89, (7.9, 6.7, 7.3, 7.4, 7.5)),
)


def reviews():
    venues = [
        dict(name=n, url="https://www.foody.vn/ha-noi/" + path, comments=c, scores=s)
        for n, path, c, s in VENUES
    ]
    aspects = [
        dict(name=k, score=round(mean(scores[i] for _, _, _, scores in VENUES), 2))
        for i, k in enumerate(ASPECTS)
    ]
    return dict(
        venues=venues,
        aspects=aspects,
        comments=sum(c for _, _, c, _ in VENUES),
        limit="Mẫu thuận tiện gồm 6 quán Hà Nội, 4 thuộc cùng chuỗi. Mỗi quán một trọng số. Số bình luận không phải số người chấm từng tiêu chí. Dữ liệu lịch sử, không đại diện cho từng phường hay riêng khách mang đi.",
    )
