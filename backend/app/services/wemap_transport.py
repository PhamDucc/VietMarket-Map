"""Fixed WeMap v2 services. Never send a request at module load, on startup or during health checks."""

import json
from typing import Any, Literal

import requests

Operation = Literal["search", "route"]
ENDPOINTS = {
    "search": "https://apis.wemap.asia/v2/geocode-2/search",
    "route": "https://apis.wemap.asia/v2/route-api/route",
}


class Transport:
    def __init__(self, key: str):
        if not key.strip():
            raise ValueError("Missing private WeMap credential")
        self._key = key.strip()

    def __call__(self, operation: Operation, params: dict[str, Any]) -> Any:
        # Keep HTTP exceptions within the budget wrapper. No redirect, retries or response logging.
        with requests.get(
            ENDPOINTS[operation],
            params={**params, "key": self._key},
            timeout=(3, 7),
            allow_redirects=False,
            stream=True,
        ) as response:
            if response.status_code != 200:
                raise requests.HTTPError("Provider unavailable", response=response)
            buf = bytearray()
            for chunk in response.iter_content(65536):
                buf.extend(chunk)
                if len(buf) > 2000000:
                    raise ValueError("Response too large")
            data = json.loads(buf)
            if self._key in json.dumps(data, ensure_ascii=False):
                raise ValueError("Unsafe provider response")
            return data
