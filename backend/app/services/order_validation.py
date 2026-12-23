"""Validate the 60/40 relative demand index against monthly aggregate orders."""

import math
from typing import Any

NOTES = {
    "ok": (
        "Tương quan thứ hạng Spearman giữa chỉ số 60/40 và tổng đơn tháng (gồm cả 0 đơn), "
        "tính độc lập với chỉ số kết hợp đơn hàng. Mẫu nhỏ hoặc thiếu độ phủ có thể lệch. "
        "Không suy diễn quan hệ nhân quả."
    ),
    "insufficient": (
        "Cần tối thiểu 5 địa bàn đủ cặp chỉ số 60/40 và số đơn hợp lệ (gồm cả 0 đơn) để tính Spearman. "
        "Chỉ nhập tổng đơn cùng ngành trong cùng một tháng."
    ),
    "constant": (
        "Một trong hai biến (chỉ số 60/40 hoặc số đơn) không đổi trên tập đủ cặp nên không xác định được "
        "tương quan Spearman."
    ),
}


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    num = float(value)
    return num if math.isfinite(num) else None


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        avg = (i + j + 1) / 2.0
        for pos in range(i, j):
            ranks[order[pos]] = avg
        i = j
    return ranks


def order_validation(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare studio.estimate `demand` (60/40) with monthly `orders` using Spearman rho."""
    pairs = [
        (d, o)
        for row in rows
        if (d := _finite(row.get("demand"))) is not None
        and (o := _finite(row.get("orders"))) is not None
        and o >= 0
    ]
    n = len(pairs)
    missing = len(rows) - n
    if n < 5:
        return {
            "n": n,
            "missing": missing,
            "rho": None,
            "status": "insufficient",
            "note": NOTES["insufficient"],
        }
    mean = (n + 1) / 2.0
    dx = [r - mean for r in _ranks([d for d, _ in pairs])]
    dy = [r - mean for r in _ranks([o for _, o in pairs])]
    sx = sum(a * a for a in dx)
    sy = sum(b * b for b in dy)
    if sx == 0.0 or sy == 0.0:
        return {"n": n, "missing": missing, "rho": None, "status": "constant", "note": NOTES["constant"]}
    rho = max(-1.0, min(1.0, sum(a * b for a, b in zip(dx, dy, strict=True)) / math.sqrt(sx * sy)))
    rho = round(rho, 4)
    return {
        "n": n,
        "missing": missing,
        "rho": 0.0 if rho == 0.0 else rho,
        "status": "ok",
        "note": NOTES["ok"],
    }
