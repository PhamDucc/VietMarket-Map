"""Nhận diện bằng tag OSM; không đoán chuỗi từ tên quán hoặc gọi dịch vụ ngoài."""

import datetime
import re
import unicodedata
from typing import Any

METHOD = "osm-brand-tags-v1"


def timestamp(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Timestamp OSM cần chuỗi ISO có múi giờ.")
    parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp OSM thiếu múi giờ.")
    return parsed.astimezone(datetime.UTC).isoformat()


def parse(data: dict[str, Any], provenance: dict[str, Any]) -> dict[str, dict[str, Any]]:
    if data.get("remark") or not isinstance(data.get("elements"), list):
        raise ValueError("Overpass thiếu elements hoặc trả remark; từ chối batch thương hiệu.")
    snapshot = timestamp(data.get("osm3s", {}).get("timestamp_osm_base"))
    records: dict[str, dict[str, Any]] = {}
    for element in data["elements"]:
        tags = element.get("tags", {})
        if not isinstance(tags, dict):
            raise ValueError("Tags OSM cần object.")
        if tags.get("amenity") != "cafe":
            continue
        kind, number = element.get("type"), element.get("id")
        if kind not in ("node", "way", "relation") or type(number) is not int or number <= 0:
            raise ValueError("POI thiếu loại/ID OSM hợp lệ.")
        key = f"{kind}/{number}"
        if key in records:
            raise ValueError("Trùng OSM ID trong batch thương hiệu.")
        raw = {field: tags.get(field) for field in ("brand", "brand:wikidata")}
        if any(value is not None and not isinstance(value, str) for value in raw.values()):
            raise ValueError("Tag thương hiệu cần chuỗi hoặc null.")
        brand = " ".join(unicodedata.normalize("NFKC", raw["brand"] or "").split()) or None
        wikidata = (raw["brand:wikidata"] or "").strip() or None
        warning = None
        if any(";" in value for value in (brand, wikidata) if value):
            brand, wikidata, resolution = None, None, "ambiguous_multiple_brands"
        else:
            if wikidata and not re.fullmatch(r"Q[1-9][0-9]*", wikidata):
                wikidata, warning = None, "invalid_wikidata"
            resolution = "brand_tag" if brand else "wikidata_only" if wikidata else "unresolved"
        records[key] = {
            "brand": brand,
            "evidence": {
                **provenance,
                "method_version": METHOD,
                "osm_id": key,
                "source_url": f"https://www.openstreetmap.org/{key}",
                "raw_tags": raw,
                "brand_wikidata": wikidata,
                "snapshot_at": snapshot,
                "object_updated_at": timestamp(element.get("timestamp")),
                "resolution": resolution,
                "warning": warning,
                "note": "Nhận diện từ tag cộng đồng, chưa xác minh hoạt động hoặc quan hệ chuỗi độc lập.",
            },
        }
    return records
