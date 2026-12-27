"""Read-only quality checks for Hanoi directory rows. Never promote a map reference."""

from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any

Row = dict[str, Any]
POINT = {"V", "A", "B", "C", "I", "E"}


def _spread(points: list[tuple[float, float]]) -> bool:
    # A conservative trigger: at least one axis spans >30 metres at Hanoi latitude.
    xs, ys = zip(*points, strict=True)
    return (max(xs) - min(xs)) * 103960 > 30 or (max(ys) - min(ys)) * 110720 > 30


def audit(records: list[Row], key: Callable[[str], str]) -> dict[str, int]:
    coords: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for r in records:
        if (
            r["tier"] in POINT
            and r.get("longitude") is not None
            and r.get("latitude") is not None
            and (address := key(r["address"] or ""))
        ):
            coords[address].append((r["longitude"], r["latitude"]))
    conflicts = {k for k, points in coords.items() if len(points) > 1 and _spread(points)}
    counts: Counter[str] = Counter()
    for r in records:
        tier = r["tier"]
        flags = []
        if tier not in POINT:
            if r.get("snapshot_note"):
                grade, note = ("estimate" if r.get("numbered") else "guide"), r["snapshot_note"]
            elif r.get("guide_tier"):
                grade, note = "guide", "Chỉ dẫn hoặc mốc tham khảo, chưa xác định trụ sở"
            else:
                grade, note = "missing", "Chưa có điểm hiển thị"
        else:
            if r.get("inside_ward") is False:
                flags.append("Ngoài ranh giới hoặc thiếu địa giới")
            if key(r["address"] or "") in conflicts:
                flags.append("Cùng địa chỉ có điểm lệch hơn 30 m")
            if r.get("road_gap_m") is not None and r["road_gap_m"] > 60:
                flags.append("Cách đoạn đường đối chiếu trên 60 m")
            if flags:
                grade, note = "check", " · ".join(flags)
            elif tier == "V":
                grade, note = "verified", "Đã duyệt địa chỉ"
            elif tier == "A":
                grade, note = "strong", "Khớp OSM mức A, chưa duyệt"
            else:
                grade, note = "estimate", "Cần xác nhận trước khi chọn mặt bằng"
        r.update(accuracy=grade, location_note=note, location_flags=flags)
        counts[grade] += 1
    return dict(counts)
