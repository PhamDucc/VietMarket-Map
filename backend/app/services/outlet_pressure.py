"""Chỉ báo áp lực số lượng cơ sở theo từng nhóm ngành (số lượng tuyệt đối).

Xếp hạng cạnh tranh (1, 1, 3) độc lập cho từng ngành `food`, `retail`, `business`
theo số lượng điểm tuyệt đối; gán hạng `0` khi không có điểm. Không chuẩn hóa theo
diện tích hay dân số và không suy diễn nhu cầu hay bão hòa thị trường.
"""

from collections.abc import Mapping, Sequence
from typing import Any

SECTORS = ("food", "retail", "business")


def _count(row: Mapping[str, Any], field: str) -> int:
    value = row.get(field)
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Giá trị '{field}' phải là số nguyên không âm.")
    return value


def _competition_ranks(values: Sequence[int]) -> list[int]:
    rank_by_value: dict[int, int] = {}
    for position, value in enumerate(sorted((v for v in values if v > 0), reverse=True), 1):
        rank_by_value.setdefault(value, position)
    return [rank_by_value[v] if v > 0 else 0 for v in values]


def pressure(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Trả danh sách mới cùng thứ tự, giữ trường cũ và thêm hạng cạnh tranh tuyệt đối."""
    items = list(rows)
    if not items:
        return []
    ranks = {sector: _competition_ranks([_count(row, sector) for row in items]) for sector in SECTORS}
    return [
        {
            **row,
            "food_rank": ranks["food"][idx],
            "retail_rank": ranks["retail"][idx],
            "business_rank": ranks["business"][idx],
        }
        for idx, row in enumerate(items)
    ]
