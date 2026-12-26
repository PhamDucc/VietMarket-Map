def explain(cells):
    for c in cells:
        c["confidence"] = (
            "Thiếu diện tích"
            if c["area"] < 15625
            else "Thiếu điểm hút khách"
            if not c["near"]
            else "Ít tín hiệu"
            if c["near"] < 5 or c["area"] < 31250
            else "Tham khảo"
        )
    return cells
