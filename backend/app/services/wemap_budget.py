"""Thread-safe in-process quota, TTL cache, and cooldown guard for WeMap calls."""

import copy
import math
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

_ERROR_MESSAGES: dict[str, str] = {
    "quota_exhausted": "WeMap quota exhausted.",
    "cooldown_active": "WeMap calls are temporarily paused.",
    "rate_limited": "WeMap rate limit reached.",
    "upstream_unavailable": "WeMap service temporarily unavailable.",
    "timeout": "WeMap request timed out.",
    "upstream_http_error": "WeMap returned an HTTP error.",
    "upstream_error": "WeMap request failed.",
    "invalid_response": "WeMap returned an invalid response.",
}
_NUMERIC_RETRY_RE = re.compile(r"\d+(?:\.\d+)?")
_MAX_COOLDOWN_S = 3600.0


class WeMapBudgetError(RuntimeError):
    """Sanitized exception carrying only a safe code and static message."""

    def __init__(self, code: str, retry_after_s: float | None = None) -> None:
        self.code = code
        self.message = _ERROR_MESSAGES.get(code, _ERROR_MESSAGES["upstream_error"])
        self.retry_after_s = retry_after_s
        super().__init__(self.message)


@dataclass(slots=True)
class _CacheEntry:
    value: dict[str, Any]
    expires_at: float


@dataclass(slots=True)
class _InFlight:
    event: threading.Event = field(default_factory=threading.Event)
    value: dict[str, Any] | None = None
    error: WeMapBudgetError | None = None


def _validate_positive_float(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{name} must be a positive finite number.")
    parsed = float(value)
    if not math.isfinite(parsed) or parsed <= 0:
        raise ValueError(f"{name} must be a positive finite number.")
    return parsed


def _extract_http_status(exc: BaseException) -> int | None:
    for attr in ("code", "status_code", "status"):
        val = getattr(exc, attr, None)
        if type(val) is int:
            return val
    resp = getattr(exc, "response", None)
    val = getattr(resp, "status_code", None)
    return val if type(val) is int else None


def _extract_retry_after(exc: BaseException, min_s: float) -> float:
    headers = getattr(exc, "headers", None)
    if headers is None:
        resp = getattr(exc, "response", None)
        headers = getattr(resp, "headers", None)
    if headers is not None and (isinstance(headers, Mapping) or hasattr(headers, "items")):
        items = headers.items()
    else:
        return min_s
    for name, raw in items:
        if isinstance(name, str) and name.lower() == "retry-after":
            text = str(raw).strip()
            if _NUMERIC_RETRY_RE.fullmatch(text):
                delay = float(text)
                if math.isfinite(delay):
                    return min(_MAX_COOLDOWN_S, max(min_s, delay))
    return min_s


def _classify_error(exc: BaseException, default_cooldown_s: float) -> tuple[str, float | None]:
    status = _extract_http_status(exc)
    if status == 429:
        return ("rate_limited", _extract_retry_after(exc, default_cooldown_s))
    if status == 503:
        return ("upstream_unavailable", _extract_retry_after(exc, default_cooldown_s))
    if status is not None:
        return ("upstream_http_error", None)
    reason = getattr(exc, "reason", None)
    if (
        isinstance(exc, TimeoutError)
        or isinstance(reason, TimeoutError)
        or "timeout" in type(exc).__name__.lower()
    ):
        return ("timeout", default_cooldown_s)
    return ("upstream_error", None)


class Budget:
    """In-process quota, bounded LRU/TTL RAM cache, and cooldown manager (never performs I/O)."""

    def __init__(
        self,
        limit: int = 0,
        *,
        ttl_s: float = 300.0,
        max_cache: int = 256,
        cooldown_s: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if type(limit) is not int or limit < 0:
            raise ValueError("limit must be a non-negative integer.")
        if type(max_cache) is not int or max_cache < 1:
            raise ValueError("max_cache must be a positive integer.")
        self._limit = limit
        self._ttl_s = _validate_positive_float(ttl_s, "ttl_s")
        self._max_cache = max_cache
        self._cooldown_s = _validate_positive_float(cooldown_s, "cooldown_s")
        self._clock = clock

        self._lock = threading.Lock()
        self._cache: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._inflight: dict[str, _InFlight] = {}
        self._used = 0
        self._cache_hits = 0
        self._succeeded = 0
        self._errors = 0
        self._blocked_quota = 0
        self._blocked_cooldown = 0
        self._cooldown_until = 0.0
        self._last_error_code: str | None = None

    def _prune_expired(self, now: float) -> None:
        expired = [k for k, entry in self._cache.items() if entry.expires_at <= now]
        for k in expired:
            del self._cache[k]

    def run(self, key: str, fetch: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        """Run `fetch` under cache, single-flight, cooldown, and quota protection."""
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Cache key must be a non-empty string.")

        follower: _InFlight | None = None
        leader: _InFlight | None = None

        with self._lock:
            now = self._clock()
            self._prune_expired(now)
            entry = self._cache.get(key)
            if entry is not None:
                self._cache.move_to_end(key)
                self._cache_hits += 1
                return copy.deepcopy(entry.value)

            existing = self._inflight.get(key)
            if existing is not None:
                follower = existing
            else:
                if now < self._cooldown_until:
                    self._blocked_cooldown += 1
                    retry_after = round(self._cooldown_until - now, 3)
                    raise WeMapBudgetError("cooldown_active", retry_after_s=retry_after)
                if self._used >= self._limit:
                    self._blocked_quota += 1
                    raise WeMapBudgetError("quota_exhausted")
                self._used += 1
                leader = _InFlight()
                self._inflight[key] = leader

        if follower is not None:
            follower.event.wait()
            if follower.error is not None:
                raise WeMapBudgetError(follower.error.code, follower.error.retry_after_s) from None
            with self._lock:
                self._cache_hits += 1
            assert follower.value is not None
            return copy.deepcopy(follower.value)

        assert leader is not None
        snapshot: dict[str, Any] | None = None
        err: WeMapBudgetError | None = None
        cooldown_delay: float | None = None

        try:
            raw = fetch()
            if not isinstance(raw, dict):
                err = WeMapBudgetError("invalid_response")
            else:
                snapshot = copy.deepcopy(raw)
        except Exception as exc:
            code, cooldown_delay = _classify_error(exc, self._cooldown_s)
            err = WeMapBudgetError(code, retry_after_s=cooldown_delay)
        finally:
            with self._lock:
                self._inflight.pop(key, None)
                if err is None and snapshot is not None:
                    now = self._clock()
                    self._prune_expired(now)
                    self._cache[key] = _CacheEntry(value=snapshot, expires_at=now + self._ttl_s)
                    self._cache.move_to_end(key)
                    while len(self._cache) > self._max_cache:
                        self._cache.popitem(last=False)
                    self._succeeded += 1
                    leader.value = snapshot
                else:
                    if err is None:
                        err = WeMapBudgetError("upstream_error")
                    self._errors += 1
                    self._last_error_code = err.code
                    if cooldown_delay is not None:
                        self._cooldown_until = max(self._cooldown_until, self._clock() + cooldown_delay)
                    leader.error = err
                leader.event.set()

        if err is not None:
            raise WeMapBudgetError(err.code, err.retry_after_s) from None
        assert snapshot is not None
        return copy.deepcopy(snapshot)

    def status(self) -> dict[str, Any]:
        """Return a safe process-local snapshot without keys, URLs, or cached payloads."""
        with self._lock:
            now = self._clock()
            self._prune_expired(now)
            cooldown_remaining = max(0.0, self._cooldown_until - now)
            return {
                "limit": self._limit,
                "used": self._used,
                "remaining": max(0, self._limit - self._used),
                "cache_size": len(self._cache),
                "max_cache": self._max_cache,
                "ttl_s": self._ttl_s,
                "cache_hits": self._cache_hits,
                "succeeded": self._succeeded,
                "errors": self._errors,
                "blocked_quota": self._blocked_quota,
                "blocked_cooldown": self._blocked_cooldown,
                "cooldown_active": cooldown_remaining > 0.0,
                "cooldown_remaining_s": round(cooldown_remaining, 3),
                "last_error_code": self._last_error_code,
            }


SHARED_BUDGET = Budget(limit=0)


def get_shared_budget() -> Budget:
    """Return the process-wide shared budget instance (defaults to limit=0)."""
    return SHARED_BUDGET
