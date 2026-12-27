"""Local signals support hypotheses, never individual attributes."""

from pipelines.coffee_needs import NEEDS

CONTEXT = {
    "education": (
        "Giữa hai buổi học",
        "Món cơ bản, giá hiển thị rõ",
        "Giờ ra vào và lối đi thực tế chưa biết.",
        "Tỷ lệ đơn món cơ bản vào giờ nghỉ",
    ),
    "office": (
        "Trước giờ làm hoặc sau bữa trưa",
        "Đặt trước theo nhóm, nhận tại một quầy",
        "Số điểm văn phòng không cho biết số nhân viên có mặt.",
        "Thời gian từ xác nhận đến nhận đơn",
    ),
    "transit": (
        "Trên đường đổi tuyến",
        "Quầy dễ nhìn, thao tác thanh toán ngắn",
        "Một trạm không cho biết lưu lượng hay hướng đi.",
        "Số đơn mang đi theo khung giờ",
    ),
}


def profiles(row):
    return [
        dict(
            key=k,
            label=v[0],
            need=v[1],
            want=v[2],
            moment=CONTEXT[k][0],
            proposal=CONTEXT[k][1] if row.get(k) else None,
            caveat=CONTEXT[k][2],
            metric=CONTEXT[k][3],
            count=row.get(k),
        )
        for k, v in NEEDS.items()
    ]
