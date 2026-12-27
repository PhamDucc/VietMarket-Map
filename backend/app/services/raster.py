"""Lưới ô vuông quanh gốc tọa độ: đánh dấu ô mà đoạn thẳng đi qua, rồi ghép ô thành vùng.

Chỉ dùng numpy và shapely. Không dùng rasterio ở đây: thư viện đó cần libexpat của hệ điều hành,
thứ môi trường serverless có thể không có.
"""

from typing import Any

import numpy as np
import shapely as sh


def touched_cells(lines: np.ndarray, radius: int, cell: float) -> np.ndarray:
    """Mặt nạ (2*radius, 2*radius), hàng 0 ở phía bắc: mọi ô có đoạn thẳng đi qua.

    lines có dạng (n, 2, 2), đơn vị mét, gốc ở giữa lưới.
    """
    size = 2 * radius
    mask = np.zeros((size, size), dtype=np.uint8)
    # Đổi sang đơn vị ô: x tăng về đông, y tăng về nam
    grid = lines / cell * np.array([1.0, -1.0]) + radius
    start, step = grid[:, 0], grid[:, 1] - grid[:, 0]
    count = len(grid)
    rows = [np.arange(count), np.arange(count)]
    cuts = [np.zeros(count), np.ones(count)]
    for axis in (0, 1):  # vị trí cắt các đường kẻ của lưới
        low = np.floor(grid[:, :, axis].min(axis=1)).astype(int) + 1
        high = np.ceil(grid[:, :, axis].max(axis=1)).astype(int) - 1
        n = np.maximum(high - low + 1, 0)
        row = np.repeat(np.arange(count), n)
        value = low[row] + np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        rows.append(row)
        cuts.append((value - start[row, axis]) / step[row, axis])
    row, cut = np.concatenate(rows), np.concatenate(cuts)
    order = np.lexsort((cut, row))
    row, cut = row[order], cut[order]
    same = row[1:] == row[:-1]
    # Giữa hai lần cắt liên tiếp, đoạn thẳng nằm trọn trong một ô
    middle = ((cut[1:] + cut[:-1]) / 2)[same]
    at = np.floor(start[row[1:][same]] + middle[:, None] * step[row[1:][same]]).astype(int)
    inside = ((at >= 0) & (at < size)).all(axis=1)
    mask[at[inside, 1], at[inside, 0]] = 1
    return mask


def region(mask: np.ndarray, radius: int, cell: float) -> Any:
    """Ghép các ô được đánh dấu thành (đa) đa giác, giữ nguyên lỗ trống."""
    edge = np.diff(np.pad(mask.astype(np.int8), ((0, 0), (1, 1))), axis=1)
    row, west = np.nonzero(edge == 1)
    _, east = np.nonzero(edge == -1)
    # Mỗi dải ô liền nhau trong một hàng là một hình chữ nhật
    return sh.union_all(
        sh.box(
            (west - radius) * cell, (radius - row - 1) * cell, (east - radius) * cell, (radius - row) * cell
        )
    )
