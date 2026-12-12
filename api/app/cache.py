"""Cache Redis. Nếu Redis lỗi thì bỏ qua cache, API vẫn chạy."""
import json
import os
import redis

_client = None


def _r():
    global _client
    if _client is None:
        _client = redis.Redis.from_url(
            os.getenv("REDIS_URL", "redis://localhost:6379/0"),
            socket_timeout=0.5, socket_connect_timeout=0.5, decode_responses=True)
    return _client


def get(key):
    try:
        v = _r().get("vmm:" + key)
        return json.loads(v) if v else None
    except Exception:
        return None


def set(key, value, ttl=300):
    try:
        _r().set("vmm:" + key, json.dumps(value, default=float), ex=ttl)
    except Exception:
        pass


def flush():
    try:
        _r().flushdb()
    except Exception:
        pass
