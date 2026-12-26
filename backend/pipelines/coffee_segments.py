from pipelines.coffee_needs import NEEDS


def segments(row):
    labels = {"education": "điểm giáo dục", "office": "điểm văn phòng", "transit": "điểm giao thông"}
    return [
        dict(
            label=title,
            signal=f"{row[k]} {labels[k]} · giả thuyết",
            need=need,
            want=want,
            action=action if row[k] else "Chưa đủ tín hiệu địa phương để ưu tiên nhóm này.",
        )
        for k, (title, need, want, action) in NEEDS.items()
    ]
