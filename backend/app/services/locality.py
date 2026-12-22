"""Bounded, offline directory examples. A locality is never an address point."""

import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from app.db.session import query
from app.repositories.company_index import DIRECTORY
from app.services.market_area import WARD_SQL
from pipelines.load.common import DATA_DIR

SAMPLE_SIZE = 5


def clean(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().strip(" .").split())


def historic_names() -> dict[str, str]:
    path = DATA_DIR / "exports/hanoi/ward_crosswalk.json"
    if not path.is_file():
        return {}
    data = json.loads(path.read_text("utf-8"))
    return data["suggestions"] if data["version"] == "VN-2025" else {}


def locality(
    address: str, current: dict[str, str], historic: dict[str, str] | None = None
) -> tuple[str, str] | None:
    parts = [clean(p) for p in re.split(r"[,;]", address) if p.strip()]
    if parts and parts[-1] in ("việt nam", "vn"):
        parts.pop()
    if parts and parts[-1] in ("hà nội", "thành phố hà nội", "tp hà nội", "tp. hà nội", "tp hn"):
        parts.pop()
    if len(parts) >= 2 and parts[-1].startswith(("huyện ", "quận ", "thị xã ")):
        name = unicodedata.normalize("NFD", parts[-2].replace("đ", "d"))
        key = "".join(c for c in name if not unicodedata.combining(c))
        if historic and key in historic:
            return historic[key], "historic_overlap"
        return None
    if parts and parts[-1] in current:
        return current[parts[-1]], "address_text"
    return None


def samples(
    wards: list[dict[str, Any]], rows: Iterable[dict[str, Any]], historic: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    current = {clean(w["name"]): w["geo_code"] for w in wards}
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen: set[tuple[str, str]] = set()
    # Ordered upstream by evidence quality, then site id. Stop filling a commune at five.
    for row in rows:
        ward = row["ward_code"]
        if row["tier"] in ("V", "A", "B", "C", "I", "E") and ward:
            method = "address_point"
        else:
            match = locality(row["address"] or "", current, historic)
            if not match or (ward and match[0] != ward):
                continue
            ward, method = match
        if len(buckets[ward]) >= SAMPLE_SIZE:
            continue
        identity = ward, row["registration_code"] or clean(row["name"])
        if identity in seen:
            continue
        seen.add(identity)
        buckets[ward].append(
            {
                "site_id": row["site_id"],
                "name": row["name"],
                "address": row["address"],
                "basis": method,
                "point_tier": row["tier"] if method == "address_point" else None,
            }
        )
    return [{"ward": w["geo_code"], "name": w["name"], "examples": buckets[w["geo_code"]]} for w in wards]


def communes() -> dict[str, Any]:
    wards = query(
        f"WITH wards AS ({WARD_SQL}) SELECT geo_code,name FROM wards WHERE lower(name) LIKE 'xã %' ORDER BY geo_code"
    )
    records = query(f"""WITH d AS ({DIRECTORY})
        SELECT site_id,name,registration_code,address,tier,ward_code FROM d
        WHERE NOT shadowed AND review <> 'rejected' AND (point_geom IS NOT NULL OR lower(address) LIKE '%xã %')
        ORDER BY CASE tier WHEN 'V' THEN 0 WHEN 'A' THEN 1 WHEN 'B' THEN 2
                 WHEN 'C' THEN 3 WHEN 'I' THEN 4 WHEN 'E' THEN 5 ELSE 6 END, site_id""")
    historic = historic_names()
    results = samples(wards, records, historic)
    return {
        "sample_limit": SAMPLE_SIZE,
        "historic_index": bool(historic),
        "historic_source": "© OpenStreetMap contributors, ODbL / VN-2025. Đối chiếu ranh cũ từ 99%, chỉ là gợi ý.",
        "results": results,
        "with_examples": sum(bool(w["examples"]) for w in results),
        "note": "Mẫu danh bạ theo xã, có thể thiếu. Chỉ lấy tọa độ từ lớp bản đồ, không ghim theo tên xã.",
    }
