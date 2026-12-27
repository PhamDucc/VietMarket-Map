"""Offline time bands from directed OSM segments. Distances use a local Hanoi projection."""

import heapq
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from zipfile import BadZipFile

import numpy as np
from fastapi import HTTPException
from shapely.affinity import affine_transform
from shapely.geometry import mapping

from app.core.datafiles import ready
from app.services.market_area import check_center, metrics
from app.services.raster import region, touched_cells
from pipelines.load.common import RAW_DIR

Mode = Literal["walk", "motorbike"]
Direction = Literal["outbound", "inbound"]
SCALE = np.array([103960.0, 110720.0])
CELL = 20
SNAP = 100
WALK_SPEED = 5 / 3.6
MAX_SPEED = 20 / 3.6
CONNECTED_M = 1000  # tổng chiều dài đường nối nhau dưới mức này thì coi là mảnh lẻ


@lru_cache(maxsize=1)
def read_graph(path: Path, changed: int, snapshot: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    with np.load(path, allow_pickle=False) as z:
        if z["version"].item() != 1 or z["snapshot"].item() != snapshot:
            raise ValueError("Invalid snapshot")
        xy, nodes, rates = z["coords"], z["nodes"], z["rates"]
    n = len(nodes)
    if (
        not n
        or nodes.shape != (n, 2)
        or xy.shape != (n, 4)
        or rates.shape != (n, 4)
        or xy.dtype != np.int32
        or nodes.dtype != np.int64
        or rates.dtype != np.uint8
        or rates.max() > 20
        or rates[:, :2].max() > 5
    ):
        raise ValueError("Invalid rows")
    return xy, nodes, rates


def network() -> tuple[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
    try:
        path = ready(RAW_DIR / "hanoi_network.npz")
        stamp = json.loads(ready(RAW_DIR / "hanoi_osm.json").read_text("utf8"))["snapshot"]
        return stamp, read_graph(path, path.stat().st_mtime_ns, stamp)
    except (OSError, ValueError, TypeError, KeyError, BadZipFile, EOFError) as e:
        raise HTTPException(
            503,
            "Thiếu mạng đường Hà Nội hoặc khác phiên bản. Nạp hanoi_network.npz và hanoi_osm.json cùng kỳ.",
        ) from e


def nearby(
    data: tuple[np.ndarray, np.ndarray, np.ndarray], center: np.ndarray, mode: Mode, seconds: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    xy, nodes, rates = data
    speed = WALK_SPEED if mode == "walk" else MAX_SPEED
    delta = (seconds * speed + SNAP) / SCALE
    west, south = (center - delta) * 1e7
    east, north = (center + delta) * 1e7
    cols = rates[:, :2] if mode == "walk" else rates[:, 2:]
    mask = (
        ((xy[:, 0] >= west) | (xy[:, 2] >= west))
        & ((xy[:, 0] <= east) | (xy[:, 2] <= east))
        & ((xy[:, 1] >= south) | (xy[:, 3] >= south))
        & ((xy[:, 1] <= north) | (xy[:, 3] <= north))
        & ((cols[:, 0] > 0) | (cols[:, 1] > 0))
    )
    points = (xy[mask].reshape(-1, 2, 2) / 1e7 - center) * SCALE
    return points, nodes[mask], cols[mask]


def anchor(points: np.ndarray, nodes: np.ndarray, offsets: np.ndarray) -> int:
    """Đoạn đường để gắn điểm vào mạng: gần nhất trong SNAP mà có nối với đường xung quanh.

    OSM có những mảnh đường lẻ (sân trường, ngõ vẽ thiếu đoạn nối). Gắn vào đó thì không đi đâu được.
    Quanh điểm chỉ toàn mảnh lẻ thì đành dùng đoạn gần nhất.
    """
    lengths = np.linalg.norm(points[:, 1] - points[:, 0], axis=1)
    tried = np.zeros(len(points), dtype=bool)
    for i in np.argsort(offsets, kind="stable").tolist():
        if offsets[i] > SNAP:
            break
        if tried[i]:
            continue
        piece = np.zeros(len(points), dtype=bool)
        piece[i] = True
        while lengths[piece].sum() < CONNECTED_M:
            wider = np.isin(nodes, nodes[piece]).any(axis=1)
            if wider.sum() == piece.sum():
                tried |= piece
                break
            piece = wider
        else:
            return i
    return int(np.argmin(offsets))


def arrivals(
    points: np.ndarray,
    nodes: np.ndarray,
    rates: np.ndarray,
    limit: int,
    direction: Direction = "outbound",
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float, np.ndarray]:
    """Split the nearest segment at the projection and preserve directional costs."""
    if not len(points):
        raise HTTPException(422, "Không có đường phù hợp gần tâm.")
    a = points[:, 0]
    vec = points[:, 1] - a
    length2 = (vec * vec).sum(axis=1)
    t = np.clip(-(a * vec).sum(axis=1) / np.maximum(length2, 1e-12), 0, 1)
    projected = a + t[:, None] * vec
    offsets = np.linalg.norm(projected, axis=1)
    idx = anchor(points, nodes, offsets)
    origin = projected[idx].copy()
    distance = float(offsets[idx])
    if distance > SNAP:
        raise HTTPException(422, "Đường dùng được cách tâm hơn 100 m.")
    # Node 0 is virtual, OSM node IDs are strictly positive.
    start = 0
    if t[idx] in (0.0, 1.0):
        start = int(nodes[idx, int(t[idx])])
    else:
        points = np.concatenate((points, points[idx : idx + 1]))
        nodes = np.concatenate((nodes, nodes[idx : idx + 1]))
        rates = np.concatenate((rates, rates[idx : idx + 1]))
        points[idx, 1] = points[-1, 0] = origin
        nodes[idx, 1] = nodes[-1, 0] = start
    lengths = np.linalg.norm(points[:, 1] - points[:, 0], axis=1)
    costs = lengths[:, None] * 3.6 / np.where(rates > 0, rates, 1)
    costs[rates == 0] = np.inf
    if direction == "inbound":
        costs = costs[:, ::-1].copy()
    graph: dict[int, list[tuple[int, float]]] = {}
    for (i, j), (ab, ba) in zip(nodes.tolist(), costs.tolist(), strict=True):
        if math.isfinite(ab):
            graph.setdefault(i, []).append((j, ab))
        if math.isfinite(ba):
            graph.setdefault(j, []).append((i, ba))
    best = {start: distance / WALK_SPEED}
    queue = [(best[start], start)]
    while queue:
        age, i = heapq.heappop(queue)
        if age > best[i]:
            continue
        for j, travel in graph.get(i, []):
            total = age + travel
            if total <= limit and total < best.get(j, math.inf):
                best[j] = total
                heapq.heappush(queue, (total, j))
    times = np.array([[best.get(i, math.inf), best.get(j, math.inf)] for i, j in nodes.tolist()])
    return points, lengths, costs, times, distance, origin


def reached(
    points: np.ndarray, lengths: np.ndarray, costs: np.ndarray, times: np.ndarray, seconds: int
) -> tuple[np.ndarray, float]:
    """Keep partial edges at the frontier. Count overlapping directions once."""
    fractions = np.zeros_like(costs, dtype=float)
    np.divide(seconds - times, costs, out=fractions, where=np.isfinite(costs) & (costs > 0))
    np.clip(fractions, 0, 1, out=fractions)
    covered = np.minimum(fractions.sum(axis=1), 1)
    full = covered >= 1
    lines = [points[full]]
    for side in (0, 1):
        take = (~full) & (fractions[:, side] > 0)
        p = points[take, side]
        end = p + (points[take, 1 - side] - p) * fractions[take, side, None]
        lines.append(np.stack((p, end), axis=1))
    return np.concatenate(lines), float(covered @ lengths)


def bands(
    data: tuple[np.ndarray, np.ndarray, np.ndarray],
    lng: float,
    lat: float,
    mode: Mode,
    minutes: list[int],
    direction: Direction = "outbound",
) -> dict[str, Any]:
    center = np.array([lng, lat])
    limit = max(minutes) * 60
    points, lengths, costs, times, distance, origin = (
        arrivals(*nearby(data, center, mode, limit), limit)
        if direction == "outbound"
        else arrivals(*nearby(data, center, mode, limit), limit, direction=direction)
    )
    radius = math.ceil((limit * (WALK_SPEED if mode == "walk" else MAX_SPEED) + SNAP) / CELL) + 4
    union = np.zeros((2 * radius, 2 * radius), dtype=np.uint8)
    zones = []
    for minute in sorted(minutes):
        lines, meters = reached(points, lengths, costs, times, minute * 60)
        if not len(lines):
            raise HTTPException(422, "Không có tuyến đi tiếp theo chiều cho phép.")
        # Mark only visited links, preserving holes instead of a convex hull.
        mask = touched_cells(lines, radius, CELL)
        for x in (-1, 0, 1):
            for y in (-1, 0, 1):
                union[1:-1, 1:-1] |= mask[1 + x : 2 * radius - 1 + x, 1 + y : 2 * radius - 1 + y]
        area = region(union, radius, CELL)
        ll = affine_transform(area, [1 / SCALE[0], 0, 0, 1 / SCALE[1], lng, lat])
        zones.append({"minutes": minute, "road_length_m": round(meters, 1), "geometry": mapping(ll)})
    return {
        "mode": mode,
        "direction": direction,
        "center": [lng, lat],
        "snap_distance_m": round(distance, 2),
        "snapped": (origin / SCALE + center).tolist(),
        "bands": zones,
        "cell_m": CELL,
        "speed_kmh": [3, 5] if mode == "walk" else [10, 15, 20],
        "note": "Vùng tích lũy quanh các đoạn đến được, mở rộng một ô 20 m để xấp xỉ mặt tiền. Đi bộ đến đường gần nhất với tốc độ 5 km/h. Tốc độ mô hình, không có ùn tắc, cấm rẽ theo quan hệ OSM hoặc điều kiện theo giờ. Dân số giả định phân bố đều theo xã. Không cộng các vùng.",
    }


def isochrones(
    lng: float, lat: float, mode: Mode, minutes: list[int], direction: Direction = "outbound"
) -> dict[str, Any]:
    check_center(lng, lat)
    stamp, data = network()
    result = (
        bands(data, lng, lat, mode, minutes)
        if direction == "outbound"
        else bands(data, lng, lat, mode, minutes, direction=direction)
    )
    metrics(result["bands"])
    result.update(
        direction=direction,
        snapshot=stamp,
        population_source="hn_plan 2025",
        attribution="© OpenStreetMap contributors, ODbL 1.0",
    )
    return result
