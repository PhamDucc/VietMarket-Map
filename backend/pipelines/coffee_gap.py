def vn(value: float) -> str:
    """Một chữ số thập phân, kiểu Việt Nam: 1.234,5."""
    return f"{value:,.1f}".translate(str.maketrans(",.", ".,"))


def gap(r):
    if r["count"] and (not r.get("area") or not r.get("population")):
        return "Thiếu diện tích hoặc dân số để so sánh."
    if not r["count"]:
        return "Thiếu quan sát cà phê. Chưa đủ dữ liệu kết luận cạnh tranh thấp."
    return f"{vn(r['count'] / r['area'])} điểm/km² · {vn(10000 * r['count'] / r['population'])} điểm/10.000 dân. Có {r['uncertain']} điểm gần nhau cần kiểm tra. Mật độ thấp cần đối chiếu độ phủ trước khi chọn vị trí."
