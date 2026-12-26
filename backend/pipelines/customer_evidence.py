"""Traceable claims from published studies, with separate limits on interpretation."""

from pipelines.coffee_sources import SOURCES


def evidence():
    return [
        dict(
            topic=topic,
            observation=source["note"],
            scope=source["title"],
            url=source["url"],
            decision=decision,
        )
        for topic, source, decision in zip(
            ("Giá", "Khẩu vị", "Trải nghiệm"),
            SOURCES,
            (
                "Đối chiếu giá menu, không gán ngân sách cho từng người.",
                "Giữ lựa chọn điều chỉnh độ đậm và độ ngọt khi thử sản phẩm.",
                "So sánh lối tiếp cận, thời gian nhận và không gian chờ.",
            ),
            strict=True,
        )
    ]
