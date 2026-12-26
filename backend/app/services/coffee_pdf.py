from io import BytesIO

from reportlab.pdfgen.canvas import Canvas

from app.services.studio_reports import font


def pdf(data, highlight: str = ""):
    buf = BytesIO()
    cv = Canvas(buf, pagesize=(595, 842))
    face = font()
    cells = data["cells"]

    def rings(c):
        g = c["geometry"]
        coords = g["coordinates"]
        return [coords[0]] if g["type"] == "Polygon" else [p[0] for p in coords]

    points = [xy for c in cells for ring in rings(c) for xy in ring]
    xs, ys = zip(*points, strict=True)
    scale = min(505 / ((max(xs) - min(xs)) * 0.934), 465 / (max(ys) - min(ys)))
    for c in cells:
        selected = c["id"] == highlight
        score = c["score"]
        cv.setFillColorRGB(
            *(
                (0.87, 0.89, 0.90)
                if score is None
                else (0.88 - 0.007 * score, 0.97 - 0.004 * score, 0.87 - 0.003 * score)
            )
        )
        cv.setStrokeColorRGB(*((0.95, 0.28, 0.05) if selected else (0.14, 0.31, 0.35)))
        cv.setLineWidth(2.5 if selected else 0.45)
        for ring in rings(c):
            p = cv.beginPath()
            for i, (x, y) in enumerate(ring):
                (p.moveTo if i == 0 else p.lineTo)(
                    45 + (x - min(xs)) * scale * 0.934, 288 + (y - min(ys)) * scale
                )
            p.close()
            cv.drawPath(p, fill=1)
    cv.setFillColorRGB(0.05, 0.2, 0.23)
    cv.setFont(face, 19)
    cv.drawString(42, 794, "Cầu Giấy · Cơ hội mở quán cà phê")
    cv.setFont(face, 10)
    cv.drawString(42, 770, "Bắc ở trên · Lưới 250 m · Xanh đậm hơn khi điểm cao hơn · Xám khi thiếu dữ liệu")
    h = data["holdout"]
    chosen = next((c for c in cells if c["id"] == highlight), None)
    lines = [
        "Điểm xét lần lượt khả năng tiếp cận (60%) và mức cạnh tranh thấp (40%).",
        "Tiếp cận dựa vào các điểm hút khách trong 400 m. Cạnh tranh dùng quán OSM trong ô.",
        "Không nội suy dân số phường. Không dùng vị trí chuỗi kiểm tra để chấm điểm.",
        f"Nhóm {h['top']} ô đầu chứa {h['hits']}/{h['sample']} điểm chuỗi, chiếm {h['area_pct']}% diện tích phường.",
        "Mẫu nhỏ. Không suy ra doanh thu, sức mua hoặc xác suất thành công.",
        "Nguồn địa điểm © OpenStreetMap contributors · ODbL · openstreetmap.org/copyright",
    ]
    if chosen:
        lines.insert(
            0,
            f"Ô {highlight} · Điểm {chosen['score'] if chosen['score'] is not None else '—'} · {chosen['confidence']}",
        )
    for i, line in enumerate(lines):
        cv.drawString(42, 235 - i * 24, line)
    cv.save()
    return buf.getvalue()
