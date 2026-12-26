"""Match specific building names, not project prefixes or approximate neighborhoods."""

import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

from app.services.address_parts import fold
from pipelines.location_match import Geography, Pin

OSM = "© OpenStreetMap contributors"
LICENSE = "ODbL 1.0"


def building_keys(address: str, named: bool = False) -> set[str]:
    result = set()
    for chunk in re.split(r"[,;]", fold(address)):
        chunk = " ".join(re.sub(r"[^a-z0-9 ]", " ", chunk).split())
        m = re.search(r"\b(?:toa nha|toa thap|chung cu|cao oc|building) (.+)$", chunk)
        if (
            not m
            and not named
            and not re.search(r"\b(?:tower|plaza|building|complex|residence|center|towers)$", chunk)
        ):
            continue
        key = (m[1] if m else chunk).strip()
        if not 6 <= len(key) <= 65 or re.match(
            r"^(?:tang|lo |so |can |khu |van phong|thuong mai|dich vu|du an|nha o|phong|\d)", key
        ):
            continue
        if key in {
            "trung tam",
            "cao tang",
            "chung cu",
            "mini hotel",
            "cao cap",
            "tap the",
            "building",
            "apartment",
            "chung cu cao cap",
        }:
            continue
        if not re.search(r"[a-z]{3}", key):
            continue
        result.add(key)
    return result


def buildings(records: list[Pin], raw: Path, geo: Geography) -> dict[str, list[Pin]]:
    index: dict[str, list[Pin]] = defaultdict(list)
    for p in records:
        if p.layer in {"offices", "residential"}:
            for k in building_keys(p.name, True):
                index[k].append(p)
    with gzip.open(raw / "hanoi_landmarks.jsonl.gz", "rt", encoding="utf8") as stream:
        for rid, kind, _, names, h, st, x, y in map(json.loads, stream):
            if kind != "building" or not names:
                continue
            for label in names:
                for key in building_keys(label, True):
                    ward = geo.ward((x, y))
                    if ward:
                        index[key].append(
                            Pin(
                                rid,
                                "building",
                                label,
                                f"{h or ''} {st or ''}".strip(),
                                ward,
                                (x, y),
                                0.7,
                                OSM,
                                LICENSE,
                            )
                        )
    return {key: list({p.rid: p for p in group}.values()) for key, group in index.items()}
