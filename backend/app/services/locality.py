"""Bounded, offline directory examples. A locality is never an address point."""

import json
import re
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from fastapi import HTTPException

from app.core.datafiles import ready
from app.db.session import query
from app.repositories.company_index import DIRECTORY
from app.services.address_parts import clean, suffix, unique_names
from app.services.market_area import WARD_SQL
from pipelines.load.common import DATA_DIR

SAMPLE_SIZE = 5


def historic_names() -> dict[str, str]:
    path = DATA_DIR / "exports/hanoi/ward_crosswalk.json"
    try:
        ready(path)
        data = json.loads(path.read_text("utf-8"))
        if not isinstance(data, dict) or data.get("version") != "VN-2025":
            raise ValueError("Unexpected boundary version")
        suggestions = data["suggestions"]
        if not isinstance(suggestions, dict) or not all(
            isinstance(v, str) and re.fullmatch("[0-9]{5}", v) for v in suggestions.values()
        ):
            raise ValueError("Invalid code")
        return suggestions
    except FileNotFoundError:
        return {}
    except (ValueError, KeyError, OSError) as error:
        raise HTTPException(503, "Kiểm tra tệp ward_crosswalk.json") from error


def locality(
    address: str, current: dict[str, str], historic: dict[str, str] | None = None
) -> tuple[str, str] | None:
    name, district = suffix(address)
    if district:
        code = (historic or {}).get(name + "|" + district)
        return (code, "historic_overlap") if code else None
    return (current[name], "address_text") if name in current else None


def samples(
    wards: list[dict[str, Any]], rows: Iterable[dict[str, Any]], historic: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    current = unique_names({w["name"]: w["geo_code"] for w in wards})
    target = set(current.values())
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
        if ward not in target or len(buckets[ward]) >= SAMPLE_SIZE:
            continue
        identity = ward, row["registration_code"] or clean(row["name"] or "")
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
    records = query(
        f"""WITH d AS ({DIRECTORY})
        SELECT site_id,name,registration_code,address,tier,ward_code FROM d
        WHERE NOT shadowed AND review <> 'rejected' AND (
            (point_geom IS NOT NULL AND ward_code=ANY(%s)) OR
            (point_geom IS NULL AND unaccent(lower(address)) ~ '(^|[,; ]+)(xa|thi tran|tt|x)[. ]'))
        ORDER BY CASE tier WHEN 'V' THEN 0 WHEN 'A' THEN 1 WHEN 'B' THEN 2
                 WHEN 'C' THEN 3 WHEN 'I' THEN 4 WHEN 'E' THEN 5 ELSE 6 END, site_id""",
        ([w["geo_code"] for w in wards],),
    )
    historic = historic_names()
    results = samples(wards, records, historic)
    return {
        "sample_limit": SAMPLE_SIZE,
        "historic_index": bool(historic),
        "historic_source": "© OpenStreetMap contributors, ODbL / VN-2025. Đối chiếu ranh cũ từ 99%, chỉ là gợi ý.",
        "results": results,
        "with_examples": sum(bool(w["examples"]) for w in results),
        "at_limit": sum(len(w["examples"]) == SAMPLE_SIZE for w in results),
        "note": "Mẫu danh bạ theo xã, có thể thiếu. Chỉ lấy tọa độ từ lớp bản đồ, không ghim theo tên xã.",
    }
