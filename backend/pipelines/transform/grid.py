"""Lưới cố định gốc (0,0) UTM48N và quy tắc pixel thuộc ô nửa kín."""

import math
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

CRS = 32648
CELL_SIZE = 250
METHOD = "worldpop-center-utm48-v1"


def cell_id(ward: str, version: str, row: int, col: int) -> str:
    return f"GRID:{ward}:{version}:{row}:{col}"


def aggregate_pixels(
    pixels: Iterable[tuple[float, float, float | None]],
) -> dict[tuple[int, int], dict[str, Any]]:
    """Pixel trên cạnh thuộc ô phía đông/bắc: floor, không làm tròn hoặc cộng đôi."""
    groups: dict[tuple[int, int], dict[str, Any]] = defaultdict(
        lambda: {"pixels_total": 0, "pixels_valid": 0, "available_sum": 0.0}
    )
    for x, y, value in pixels:
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("Tâm pixel sau chuyển CRS không hữu hạn.")
        key = (math.floor(y / CELL_SIZE), math.floor(x / CELL_SIZE))
        group = groups[key]
        group["pixels_total"] += 1
        if value is not None and math.isfinite(value) and value >= 0:
            group["pixels_valid"] += 1
            group["available_sum"] += value
    for group in groups.values():
        group["coverage"] = group["pixels_valid"] / group["pixels_total"]
        group["population"] = (
            group["available_sum"] if group["pixels_valid"] == group["pixels_total"] else None
        )
    return dict(groups)


def neighbors(row: int, col: int) -> list[tuple[int, int]]:
    """Đề xuất 8 ô kề cộng ô hiện tại; consumer còn phải lọc cùng phường/phiên bản."""
    return [(row + dy, col + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
