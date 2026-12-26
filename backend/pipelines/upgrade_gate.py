"""Conservative gate for preferring an unverified address/brand match over a guide pin."""

import math
from typing import Any, Literal

from pipelines.location_match import Pin, meters

Action = Literal["prefer", "review", "keep"]

HANOI_LON_MIN = 105.0
HANOI_LON_MAX = 107.0
HANOI_LAT_MIN = 20.0
HANOI_LAT_MAX = 22.0
MAX_DISTANCE_M = 100.0
ALLOWED_METHODS = frozenset({"address", "brand"})


def _finite_coord(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, int | float) and math.isfinite(value)


def _coords(xy: Any) -> tuple[float, float] | None:
    if not isinstance(xy, tuple | list) or len(xy) != 2:
        return None
    lon, lat = xy
    if not (_finite_coord(lon) and _finite_coord(lat)):
        return None
    return (float(lon), float(lat))


def _in_hanoi(xy: tuple[float, float]) -> bool:
    lon, lat = xy
    return HANOI_LON_MIN <= lon <= HANOI_LON_MAX and HANOI_LAT_MIN <= lat <= HANOI_LAT_MAX


def _result(action: Action, distance_m: float | None, reason: str) -> dict[str, Any]:
    return {
        "action": action,
        "distance_m": distance_m,
        "reason": reason,
        "verified": False,
    }


def evaluate(old: Pin, new: Pin, method: str, same_address: bool) -> dict[str, Any]:
    """Decide whether to prefer `new` over an existing guide pin, send to review, or keep `old`.

    Never promotes any match to verified (`verified` is always False).
    """
    if not isinstance(old, Pin) or not isinstance(new, Pin):
        return _result("keep", None, "invalid_pin")

    old_xy = _coords(old.xy)
    new_xy = _coords(new.xy)
    if old_xy is None or new_xy is None:
        return _result("keep", None, "invalid_coordinates")

    if not (_in_hanoi(old_xy) and _in_hanoi(new_xy)):
        return _result("keep", None, "outside_hanoi")

    raw_distance = meters(old_xy, new_xy)
    if not math.isfinite(raw_distance):
        return _result("keep", None, "invalid_coordinates")
    distance = round(raw_distance, 2)

    old_ward = old.ward.strip() if isinstance(old.ward, str) else ""
    new_ward = new.ward.strip() if isinstance(new.ward, str) else ""
    if not old_ward or not new_ward:
        return _result("keep", distance, "missing_ward")

    if not isinstance(method, str) or method not in ALLOWED_METHODS:
        return _result("keep", distance, "unsupported_method")

    if same_address is not True:
        return _result("keep", distance, "address_not_matched")

    if old_ward != new_ward:
        return _result("review", distance, "ward_mismatch")

    if raw_distance > MAX_DISTANCE_M:
        return _result("review", distance, "distance_exceeded")

    return _result("prefer", distance, "within_threshold")
