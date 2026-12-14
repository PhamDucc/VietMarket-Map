"""Tải dữ liệu thô từ OpenStreetMap qua Overpass API."""

import os
import sys
import time
from typing import Any

import requests

ENDPOINTS = [
    os.getenv("OVERPASS_URL", "https://overpass-api.de/api/interpreter"),
    "https://overpass.private.coffee/api/interpreter",
]
HEADERS = {"User-Agent": "VietMarketMap-student-project/0.3"}

Bbox = tuple[float, float, float, float]  # south, west, north, east


def overpass(query: str) -> dict[str, Any]:
    last: Exception | None = None
    for url in ENDPOINTS:
        for method in ("POST", "GET"):
            try:
                if method == "POST":
                    r = requests.post(url, data={"data": query}, headers=HEADERS, timeout=(15, 240))
                else:
                    r = requests.get(url, params={"data": query}, headers=HEADERS, timeout=(15, 240))
                r.raise_for_status()
                data: dict[str, Any] = r.json()
                if data.get("remark") or not isinstance(data.get("elements"), list):
                    raise ValueError(
                        "Overpass trả cảnh báo hoặc thiếu elements; không nạp kết quả có thể bị cắt."
                    )
                data["_vmm_request"] = {"endpoint": url, "method": method, "query": query}
                return data
            except Exception as e:  # noqa: BLE001
                last = e
                print(f"  ! {url} lỗi ({e}); thử lại...", file=sys.stderr)
                time.sleep(5)
    raise SystemExit(f"Không gọi được Overpass: {last}")


def bbox_str(bbox: Bbox) -> str:
    return ",".join(str(x) for x in bbox)


def probe_admin_levels(bbox: Bbox) -> dict[str, Any]:
    return overpass(f'[out:json][timeout:120];rel["boundary"="administrative"]({bbox_str(bbox)});out tags;')


def fetch_boundaries(bbox: Bbox, admin_level: str) -> dict[str, Any]:
    return overpass(
        f'[out:json][timeout:240];rel["boundary"="administrative"]'
        f'["admin_level"="{admin_level}"]({bbox_str(bbox)});out geom;'
    )


def fetch_pois(bbox: Bbox) -> dict[str, Any]:
    bb = bbox_str(bbox)
    return overpass(f"""[out:json][timeout:240];
(
  nwr["amenity"="cafe"]({bb});
  nwr["amenity"~"^(school|university|college)$"]({bb});
  nwr["office"]({bb});
  node["highway"="bus_stop"]({bb});
  nwr["railway"~"^(station|halt)$"]({bb});
);
out center meta;""")


def fetch_roads(bbox: Bbox) -> dict[str, Any]:
    return overpass(f"""[out:json][timeout:240];
        way["highway"~"^(primary|secondary|tertiary)(_link)?$"]({bbox_str(bbox)});out geom meta;""")
