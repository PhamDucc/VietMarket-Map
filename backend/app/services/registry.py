"""Supplement the directory without changing source identity or verified addresses."""

import json
import re
from collections import defaultdict
from typing import Any

from app.core.datafiles import ready
from app.services.industry import hint
from pipelines.load.common import DATA_DIR

Row = dict[str, Any]


def supplement() -> dict[str, Row]:
    path = ready(DATA_DIR / "exports/hanoi/registry_delta.json")
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text("utf8"))
    if not isinstance(raw, dict):
        raise ValueError("Invalid registry supplement")
    return raw


def classify(records: list[Row], extra: dict[str, Row]) -> None:
    catalog: dict[str, dict[str, str]] = defaultdict(dict)
    for row in records:
        sid = row["site_id"]
        info = extra.get(sid)
        row["industry"] = (row.get("industry") or "").strip()
        row["address"] = row.get("address") or ""
        row["name"] = row.get("name") or ""
        row["basis"] = "directory" if row["industry"] else "unknown"
        row["evidence"] = None
        if (
            isinstance(info, dict)
            and isinstance(info.get("registration"), str)
            and isinstance(info.get("collected"), str)
            and isinstance(info.get("industry"), str)
            and re.fullmatch(r"HN-\d+", sid)
            and row["name"] == info.get("ten")
            and row["address"] == info.get("dia_chi")
            and row["url"] == info.get("nguon")
            and (
                info.get("registration") == ""
                or re.fullmatch(r"\d{10}(?:-?\d{3})?", info.get("registration", ""))
            )
            and (
                not row["registration_code"]
                or row["registration_code"] == info["registration"].replace("-", "")
            )
        ):
            if info["registration"]:
                row["registration_code"] = info["registration"].replace("-", "")
            if not row["industry"] and info["industry"].strip():
                row.update(
                    industry=info["industry"].strip(), basis="public_detail", evidence=info["collected"]
                )
        if row["registration_code"] and row["industry"]:
            catalog[row["registration_code"]][row["industry"].strip().casefold()] = sid
    index = {r["site_id"]: r for r in records}
    for row in records:
        if row["industry"]:
            continue
        labels = catalog[row["registration_code"]]
        source = next(iter(labels.values()), None)
        suggestion = hint(
            {
                "variants": len(labels),
                "reference_site": source,
                "label": index[source]["industry"] if source else None,
                "name": row["name"],
            }
        )
        if suggestion:
            row.update(
                basis=suggestion["basis"], industry=suggestion["suggestion"], evidence=suggestion["evidence"]
            )
