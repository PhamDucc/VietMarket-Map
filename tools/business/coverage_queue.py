"""Coverage audit over unresolved, non-shadowed company records, never a geocoder."""

from collections import Counter

from company_map import before_ward, unsafe_address
from location_checks import LANE, historic_name
from toa_do import cleanq


def pending(directory, base, extra):
    for sid, row in directory.items():
        loc = base[sid]["location"] or {}
        if (
            sid in extra
            or row["trang_thai_vi_tri"] != "chua_co_diem"
            or not row["dia_chi"].strip()
            or loc.get("tier") not in (None, "R", "Z", "N")
        ):
            continue
        address = cleanq(row["dia_chi"])
        old = historic_name(address)
        alley = bool(LANE.search(address))
        yield {
            "site_id": sid,
            "address": address,
            "urban_lane": bool(old and old.startswith("phuong ") and alley),
            "historic": old or "",
            "context": loc.get("method") or "none",
            "cause": "ambiguous"
            if unsafe_address(before_ward(address))
            else (
                "lane_needs_number"
                if loc.get("method") == "alley"
                else "lane_unresolved"
                if alley
                else "street_needs_number"
                if loc.get("tier") == "R"
                else "reference_only"
                if loc
                else "missing_geometry"
            ),
        }


def profile(rows):
    return {
        "records": len(rows),
        "addresses": len({r["address"].casefold() for r in rows}),
        "causes": dict(Counter(r["cause"] for r in rows)),
        "context": dict(Counter(r["context"] for r in rows)),
    }
