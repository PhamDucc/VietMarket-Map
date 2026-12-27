"""Compare supply with catchment proxies within the same type of administrative unit."""

from statistics import median

from app.services.menu import MENU
from pipelines.coffee_gap import vn


def compare_supply(row, rows):
    kind = row["name"].split()[0].lower()
    peers = [
        w
        for w in rows
        if w["name"].split()[0].lower() == kind and w.get("area") and w.get("population") and w.get("count")
    ]

    def scale(w, key):
        return w[key] * 10000 / w["population"] if key == "count" else w[key] / w["area"]

    results = {}
    for key in ("education", "office", "transit", "count"):
        values = [scale(w, key) for w in peers if w.get(key) is not None]
        value = scale(row, key) if row.get(key) and row.get("area") and row.get("population") else None
        ref = median(values) if values else None
        results[key] = dict(
            value=round(value, 2) if value is not None else None,
            reference=round(ref, 2) if ref is not None else None,
            side=None if value is None or ref is None else (value > ref) - (value < ref),
        )
    return dict(
        metrics=results,
        peers=len(peers),
        kind=kind,
        prices=[dict(group=k, brand=b, item=n, amount=v, url=u) for k, b, n, v, u in MENU],
    )


def verdict(balance) -> str:
    """Một, hai câu cho hồ sơ phường: văn phòng và nguồn cung quán so với trung vị cùng loại địa bàn."""
    office, supply = balance["metrics"]["office"], balance["metrics"]["count"]
    peers = f"trung vị {balance['peers']} {balance['kind']} có dữ liệu"
    if supply["side"] is None:
        return "Chưa đủ dữ liệu để so nguồn cung quán với địa bàn khác."
    text = f"{vn(supply['value'])} quán trên 10.000 dân, {peers}: {vn(supply['reference'])}. "
    if office["side"] is not None:
        text += f"{vn(office['value'])} điểm văn phòng trên km², trung vị: {vn(office['reference'])}. "
    if supply["side"] > 0:
        return text + "Nguồn cung đã cao: cân nhắc kỹ và cần khác biệt rõ trước khi mở thêm."
    return text + "Nguồn cung không cao hơn trung vị, nhưng số thấp có thể do dữ liệu thiếu."
