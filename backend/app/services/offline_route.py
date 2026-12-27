"""Offline directed Dijkstra routing fallback on the local Hanoi OSM network."""

import heapq
import math
from typing import Any

import numpy as np
from fastapi import HTTPException

from app.services import isochrones as isochrones_svc
from app.services.isochrones import SCALE, SNAP, WALK_SPEED, Mode

HANOI_BBOX: tuple[float, float, float, float] = (105.28, 20.56, 106.08, 21.39)
MAX_STRAIGHT_M = 5000.0
WINDOW_PADDING_M = 1000.0
NOTE = (
    "Tuyến dự phòng ngoại tuyến theo Dijkstra có hướng trên mạng OSM Hà Nội trong vùng giới hạn "
    "(tối đa 5 km đường chim bay). Chưa tính ùn tắc, cấm rẽ theo quan hệ OSM hay đèn tín hiệu; "
    "đoạn nối ra đường gần nhất ước tính đi bộ 5 km/h."
)


class NoPath(HTTPException):
    """Hai điểm đều gần đường nhưng hai đoạn đường đó không nối được với nhau."""


def _validate_mode(mode: str) -> Mode:
    if mode == "walk":
        return "walk"
    if mode == "motorbike":
        return "motorbike"
    raise HTTPException(422, "Chế độ di chuyển chỉ hỗ trợ walk hoặc motorbike.")


def _validate_point(point: tuple[float, float], label: str) -> tuple[float, float]:
    if not isinstance(point, tuple | list) or len(point) != 2:
        raise HTTPException(422, f"{label} phải là cặp tọa độ (lng, lat).")
    raw_lng, raw_lat = point
    if (
        isinstance(raw_lng, bool)
        or isinstance(raw_lat, bool)
        or not isinstance(raw_lng, int | float)
        or not isinstance(raw_lat, int | float)
    ):
        raise HTTPException(422, f"{label} phải chứa số thực hợp lệ.")
    lng, lat = float(raw_lng), float(raw_lat)
    if not (math.isfinite(lng) and math.isfinite(lat)):
        raise HTTPException(422, f"{label} phải chứa tọa độ hữu hạn.")
    min_lng, min_lat, max_lng, max_lat = HANOI_BBOX
    if not (min_lng <= lng <= max_lng and min_lat <= lat <= max_lat):
        raise HTTPException(422, f"{label} nằm ngoài phạm vi Hà Nội.")
    return (lng, lat)


def _project(
    points: np.ndarray, target_xy: np.ndarray, nodes: np.ndarray | None = None
) -> tuple[int, float, np.ndarray, float]:
    """Hình chiếu lên đoạn gần nhất; có `nodes` thì bỏ qua mảnh đường lẻ."""
    a = points[:, 0]
    vec = points[:, 1] - a
    length2 = (vec * vec).sum(axis=1)
    t = np.clip(((target_xy - a) * vec).sum(axis=1) / np.maximum(length2, 1e-12), 0.0, 1.0)
    projected = a + t[:, None] * vec
    offsets = np.linalg.norm(projected - target_xy, axis=1)
    idx = int(np.argmin(offsets)) if nodes is None else isochrones_svc.anchor(points, nodes, offsets)
    return idx, float(t[idx]), projected[idx].copy(), float(offsets[idx])


def _to_lng_lat(ref: np.ndarray, xy: tuple[float, float]) -> list[float]:
    return [
        round(float(ref[0]) + xy[0] / float(SCALE[0]), 7),
        round(float(ref[1]) + xy[1] / float(SCALE[1]), 7),
    ]


def route_on_network(
    data: tuple[np.ndarray, np.ndarray, np.ndarray],
    origin: tuple[float, float],
    destination: tuple[float, float],
    mode: Mode = "walk",
    connected: bool = False,
) -> dict[str, Any]:
    """Compute a shortest directed path inside a bounded local Hanoi window.

    `connected`: gắn hai đầu vào đoạn đường có nối với mạng, thay vì đoạn gần nhất.
    """
    valid_mode = _validate_mode(mode)
    o_ll = _validate_point(origin, "Điểm xuất phát")
    d_ll = _validate_point(destination, "Điểm đích")

    origin_arr = np.array(o_ll, dtype=float)
    dest_arr = np.array(d_ll, dtype=float)
    straight_m = float(np.linalg.norm((dest_arr - origin_arr) * SCALE))
    if straight_m > MAX_STRAIGHT_M:
        raise HTTPException(422, "Hai điểm cách nhau quá xa (tối đa 5 km đường chim bay).")

    xy, nodes, rates = data
    ref = (origin_arr + dest_arr) * 0.5
    pad = WINDOW_PADDING_M / SCALE
    min_ll = np.minimum(origin_arr, dest_arr) - pad
    max_ll = np.maximum(origin_arr, dest_arr) + pad
    west, south = min_ll * 1e7
    east, north = max_ll * 1e7
    cols = rates[:, :2] if valid_mode == "walk" else rates[:, 2:]
    mask = (
        ((xy[:, 0] >= west) | (xy[:, 2] >= west))
        & ((xy[:, 0] <= east) | (xy[:, 2] <= east))
        & ((xy[:, 1] >= south) | (xy[:, 3] >= south))
        & ((xy[:, 1] <= north) | (xy[:, 3] <= north))
        & ((cols[:, 0] > 0) | (cols[:, 1] > 0))
    )
    if not mask.any():
        raise HTTPException(422, "Không có đường phù hợp trong vùng xét.")

    points = (xy[mask].reshape(-1, 2, 2) / 1e7 - ref) * SCALE
    seg_nodes = nodes[mask]
    seg_rates = cols[mask]
    origin_xy = (origin_arr - ref) * SCALE
    dest_xy = (dest_arr - ref) * SCALE

    anchors = seg_nodes if connected else None
    idx_o, t_o, proj_o, origin_dist = _project(points, origin_xy, anchors)
    idx_d, t_d, proj_d, dest_dist = _project(points, dest_xy, anchors)
    if origin_dist > SNAP or dest_dist > SNAP:
        raise HTTPException(422, "Điểm xuất phát hoặc điểm đích cách đường dùng được hơn 100 m.")

    node_xy: dict[int, tuple[float, float]] = {}
    for seg_i, (u, v) in enumerate(seg_nodes.tolist()):
        node_xy[u] = (float(points[seg_i, 0, 0]), float(points[seg_i, 0, 1]))
        node_xy[v] = (float(points[seg_i, 1, 0]), float(points[seg_i, 1, 1]))

    splits: dict[int, list[tuple[float, int]]] = {}
    if t_o == 0.0:
        start_node = int(seg_nodes[idx_o, 0])
    elif t_o == 1.0:
        start_node = int(seg_nodes[idx_o, 1])
    else:
        start_node = -1
        node_xy[start_node] = (float(proj_o[0]), float(proj_o[1]))
        splits.setdefault(idx_o, []).append((t_o, start_node))

    if idx_d == idx_o and t_d == t_o:
        end_node = start_node
    elif t_d == 0.0:
        end_node = int(seg_nodes[idx_d, 0])
    elif t_d == 1.0:
        end_node = int(seg_nodes[idx_d, 1])
    else:
        end_node = -2
        node_xy[end_node] = (float(proj_d[0]), float(proj_d[1]))
        splits.setdefault(idx_d, []).append((t_d, end_node))

    graph: dict[int, list[tuple[int, float, float]]] = {}
    for seg_i, ((u, v), (r_ab, r_ba)) in enumerate(zip(seg_nodes.tolist(), seg_rates.tolist(), strict=True)):
        chain = [u, *(nid for _, nid in sorted(splits.get(seg_i, []))), v]
        for a_id, b_id in zip(chain, chain[1:], strict=False):
            if a_id == b_id:
                continue
            ax, ay = node_xy[a_id]
            bx, by = node_xy[b_id]
            seg_len = math.hypot(bx - ax, by - ay)
            if r_ab > 0:
                graph.setdefault(a_id, []).append((b_id, seg_len * 3.6 / r_ab, seg_len))
            if r_ba > 0:
                graph.setdefault(b_id, []).append((a_id, seg_len * 3.6 / r_ba, seg_len))

    if start_node == end_node:
        path_nodes = [start_node]
        road_dur_s = 0.0
        road_dist_m = 0.0
    else:
        best: dict[int, tuple[float, float]] = {start_node: (0.0, 0.0)}
        prev: dict[int, int] = {}
        heap: list[tuple[float, float, int]] = [(0.0, 0.0, start_node)]
        while heap:
            dur, dist, cur = heapq.heappop(heap)
            if (dur, dist) > best[cur]:
                continue
            if cur == end_node:
                break
            for nxt, edge_dur, edge_dist in graph.get(cur, []):
                cand = (dur + edge_dur, dist + edge_dist)
                if cand < best.get(nxt, (math.inf, math.inf)):
                    best[nxt] = cand
                    prev[nxt] = cur
                    heapq.heappush(heap, (cand[0], cand[1], nxt))

        if end_node not in best:
            raise NoPath(422, "Không tìm thấy tuyến đường kết nối theo chiều cho phép.")

        road_dur_s, road_dist_m = best[end_node]
        path_nodes = [end_node]
        cur = end_node
        while cur != start_node:
            cur = prev[cur]
            path_nodes.append(cur)
        path_nodes.reverse()

    coords: list[list[float]] = []
    for nid in path_nodes:
        ll = _to_lng_lat(ref, node_xy[nid])
        if not coords or coords[-1] != ll:
            coords.append(ll)
    if len(coords) == 1:
        coords.append(list(coords[0]))

    snap_total_m = origin_dist + dest_dist
    origin_snap_m = round(origin_dist, 2)
    dest_snap_m = round(dest_dist, 2)
    return {
        "source": "osm_offline",
        "mode": valid_mode,
        "origin": [o_ll[0], o_ll[1]],
        "destination": [d_ll[0], d_ll[1]],
        "distance_m": round(road_dist_m + snap_total_m, 1),
        "duration_s": round(road_dur_s + snap_total_m / WALK_SPEED, 1),
        "geometry": {"type": "LineString", "coordinates": coords},
        "origin_snap_m": origin_snap_m,
        "destination_snap_m": dest_snap_m,
        "snap_distances_m": {"origin": origin_snap_m, "destination": dest_snap_m},
        "snapped_origin": _to_lng_lat(ref, (float(proj_o[0]), float(proj_o[1]))),
        "snapped_destination": _to_lng_lat(ref, (float(proj_d[0]), float(proj_d[1]))),
        "attribution": "© OpenStreetMap contributors, ODbL 1.0",
        "note": NOTE,
    }


def route(
    origin: tuple[float, float], destination: tuple[float, float], mode: Mode = "walk"
) -> dict[str, Any]:
    """Compute an offline route fallback using the shared `isochrones.network()` graph."""
    valid_mode = _validate_mode(mode)
    o_ll = _validate_point(origin, "Điểm xuất phát")
    d_ll = _validate_point(destination, "Điểm đích")
    straight_m = float(np.linalg.norm((np.array(d_ll) - np.array(o_ll)) * SCALE))
    if straight_m > MAX_STRAIGHT_M:
        raise HTTPException(422, "Hai điểm cách nhau quá xa (tối đa 5 km đường chim bay).")
    stamp, data = isochrones_svc.network()
    try:
        result = route_on_network(data, o_ll, d_ll, valid_mode)
    except NoPath:
        result = route_on_network(data, o_ll, d_ll, valid_mode, connected=True)
    result["snapshot"] = stamp
    return result
