"""Explicitly enabled, process-local WeMap gateway. Default deployment is offline."""

import json
import threading
from collections.abc import Callable
from functools import lru_cache
from typing import Any

from app.core.config import get_settings
from app.services.wemap_budget import Budget, WeMapBudgetError, get_shared_budget
from app.services.wemap_core import search_json
from app.services.wemap_transport import Operation, Transport


class Gateway:
    def __init__(self, budget: Budget, send: Callable[[Operation, dict[str, Any]], Any] | None = None):
        self.budget = budget
        self.send = send

    def status(self) -> dict[str, Any]:
        return {
            **self.budget.status(),
            "enabled": self.send is not None,
            "scope": "process",
            "provider_quota": None,
        }

    def execute(
        self, op: Operation, params: dict[str, Any], parse: Callable[[Any], dict[str, Any]]
    ) -> tuple[dict[str, Any] | None, str | None]:
        send = self.send
        if send is None:
            return None, "offline"
        key = json.dumps([op, params], sort_keys=True, ensure_ascii=False, allow_nan=False)
        try:
            return self.budget.run(key, lambda: parse(send(op, params))), None
        except WeMapBudgetError as exc:
            return None, exc.code

    def search(self, q: str) -> tuple[list[dict[str, Any]], str | None]:
        text = " ".join(q.split())
        if len(text) < 3:
            return [], "short_query"
        params = {
            "q": text,
            "format": "jsonv2",
            "limit": 5,
            "addressdetails": 1,
            "viewbox": "105.28,20.56,106.08,21.39",
            "bounded": 1,
        }
        data, reason = self.execute(
            "search",
            params,
            lambda raw: {
                "places": [
                    p for p in search_json(raw) if 105.28 <= p["lng"] <= 106.08 and 20.56 <= p["lat"] <= 21.39
                ]
            },
        )
        if data is None:
            return [], reason
        return (data["places"], None) if data["places"] else ([], "no_match")


@lru_cache(maxsize=1)
def _configured_gateway() -> Gateway:
    s = get_settings()
    if (
        s.wemap_backend_enabled
        and s.wemap_backend_budget > 0
        and s.wemap_backend_key
        and s.wemap_operator_secret
        and len(s.wemap_operator_secret.get_secret_value().strip()) >= 24
        and s.wemap_operator_secret.get_secret_value() != s.wemap_backend_key.get_secret_value()
        and s.wemap_backend_key.get_secret_value().strip()
    ):
        return Gateway(Budget(s.wemap_backend_budget), Transport(s.wemap_backend_key.get_secret_value()))
    return Gateway(get_shared_budget())


_init_lock = threading.Lock()


def gateway() -> Gateway:
    # lru_cache alone permits multiple initializations on a concurrent cold start.
    with _init_lock:
        return _configured_gateway()
