"""Tải hai nguồn mở bổ sung cho Hà Nội, bỏ mọi thông tin liên hệ. Chỉ dùng thư viện chuẩn.

  docker run --rm -v "$PWD:/w" python:3.12-slim python /w/tools/business/extra_fetch.py

- data/raw/chains_hanoi.jsonl.gz: cửa hàng lấy từ website chính hãng, do AllThePlaces thu thập (CC0-1.0).
- data/raw/osm_cafes.jsonl.gz: quán cà phê, trà trên OpenStreetMap kèm ngày sửa, ngày kiểm tra (ODbL).
Sau đó chạy pipelines.open_market --apply và pipelines.cafe_evidence --apply.
"""

import gzip
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

RAW = Path(__file__).resolve().parents[2] / "data/raw"
LATEST = "https://data.alltheplaces.xyz/runs/latest.json"
OVERPASS = "https://overpass-api.de/api/interpreter"
WEST, SOUTH, EAST, NORTH = 105.27, 20.55, 106.03, 21.40
SPIDERS = (
    "circle_k_vn",
    "pizza_hut_vn",
    "techcombank_vn",
    "trung_nguyen_coffee_vn",
    "vietnam_post_vn",
    "winmart_vn",
)
QUERY = f"""[out:json][timeout:80];(
nwr["amenity"="cafe"]({SOUTH},{WEST},{NORTH},{EAST});
nwr["shop"~"^(coffee|tea|bubble_tea|beverages)$"]({SOUTH},{WEST},{NORTH},{EAST});
nwr["cuisine"~"coffee|tea|juice"]({SOUTH},{WEST},{NORTH},{EAST}););out meta center;"""


def get(url: str, data: bytes | None = None):
    with urlopen(Request(url, data, {"User-Agent": "open-data-import/1.0"}), timeout=120) as res:
        return json.load(res)


def save(name: str, rows: list) -> None:
    part = RAW / (name + ".part")
    with gzip.open(part, "wt", encoding="utf8") as out:
        out.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    part.replace(RAW / name)
    print(name, len(rows))


def chains(base: str, spider: str) -> list[dict]:
    rows = []
    for f in get(f"{base}/output/{spider}.geojson")["features"]:
        p, geom = f["properties"], f.get("geometry") or {}
        if geom.get("type") != "Point":
            continue
        x, y = geom["coordinates"][:2]
        if not (WEST < x < EAST and SOUTH < y < NORTH):
            continue
        rows.append(
            dict(
                id=f"{spider}/{p['ref']}",
                brand=p.get("brand") or p.get("operator"),
                name=p.get("name") or "",
                branch=p.get("branch") or "",
                kind=p.get("shop") or p.get("amenity") or "",
                address=p.get("addr:full") or p.get("addr:street_address") or "",
                state=p.get("addr:state") or "",
                x=x,
                y=y,
            )
        )
    return rows


def cafes() -> list[dict]:
    rows = []
    for e in get(OVERPASS, urlencode({"data": QUERY}).encode())["elements"]:
        t, at = e.get("tags", {}), e.get("center", e)
        row = dict(id=f"{e['type']}/{e['id']}", name=t.get("name", ""), x=at["lon"], y=at["lat"])
        row |= dict(edited=e["timestamp"][:10], checked=t.get("check_date", ""))
        rows.append(row | dict(takeaway=t.get("takeaway", ""), hours=t.get("opening_hours", "")))
    return sorted(rows, key=lambda r: r["id"])


def main() -> None:
    run = get(LATEST)
    base = "https://alltheplaces-data.openaddresses.io/runs/" + run["run_id"]
    with ThreadPoolExecutor(4) as pool:
        osm = pool.submit(cafes)
        found = list(pool.map(lambda s: chains(base, s), SPIDERS))
    day = run["run_id"][:10]
    save("chains_hanoi.jsonl.gz", [r | dict(observed=day) for rows in found for r in rows])
    save("osm_cafes.jsonl.gz", osm.result())


if __name__ == "__main__":
    main()
