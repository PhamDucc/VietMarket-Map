"""Index observations independently of company names; do not count repeated pins as votes."""

import gzip
import json
import re
from collections import defaultdict
from functools import lru_cache

from app.services.address_parts import clean
from pipelines.address_variants import normalized
from pipelines.location_buildings import LICENSE, OSM
from pipelines.location_match import Pin, meters


def observations(raw, geo):
    path = raw / "extra_osm.jsonl.gz"
    if path.is_file():
        with gzip.open(path, "rt", encoding="utf8") as stream:
            for rid, entrance, name, house, street, full, x, y in map(json.loads, stream):
                address = full or (f"{house} {street}" if house and street else "")
                ward = geo.ward((x, y))
                if ward and (address or name):
                    yield Pin(
                        rid,
                        "entrance" if entrance else "osm",
                        name,
                        address,
                        ward,
                        (x, y),
                        0.85,
                        OSM,
                        LICENSE,
                    )
    path = raw / "extra_places.jsonl.gz"
    if path.is_file():
        with gzip.open(path, "rt", encoding="utf8") as stream:
            for rid, name, address, conf, _, x, y, src, lic in map(json.loads, stream):
                ward = geo.ward((x, y))
                if ward:
                    yield Pin(
                        rid,
                        "overture",
                        name,
                        address,
                        ward,
                        (x, y),
                        min(0.8, conf),
                        "Overture Maps · " + src,
                        lic,
                        observed="2026-12-16",
                    )


def landmarks(text):
    for part in re.split("[,;]", clean(text)):
        part = part.strip(" .-")
        m = re.search(
            r"\b(?:kđt(?: mới)?|khu đô thị(?: mới)?|khu dân cư|chung cư|tòa nhà|toà nhà|tổ hợp|khu nhà ở|khu công nghiệp|kcn|khu tập thể|ktt) ([\w -]+)$",
            part,
        )
        if (
            m
            and m[1] not in {"cao tầng", "thương mại", "nhà ở xã hội"}
            and 2 <= len(m[1].split()) <= 7
            and len(m[1]) >= 5
        ):
            yield "project", m[1].strip()
        m = re.search(r"\b(?:thôn|xóm|làng) ([a-zÀ-ỹ0-9 ]+)$", part)
        if m and 2 <= len(m[1].split()) <= 5 and not m[1].isdigit():
            yield "settlement", m[1].strip()
        m = re.search(
            r"\b(?:vinhomes (?:smart city|smartcity|ocean park|riverside|gardenia|green bay|metropolis)|times city|royal city|the manor|keangnam|hpc landmark|lotte center|ecohome|goldmark city)\b",
            part,
        )
        if m:
            yield "project", m[0]


def address_key(value):
    first = re.split(r"[,;]", value, maxsplit=1)[0]
    if "/" in value or re.search(r"\d\s*[-–&+]\s*\d", value):
        return None
    return normalized(value) or normalized(first)


def tight(pins, radius):
    if not pins:
        return None
    if len({p.ward for p in pins}) != 1:
        return None
    winner = min(pins, key=lambda p: (p.layer != "entrance", p.layer != "osm", -p.score, p.rid))
    return winner if all(meters(p.xy, winner.xy) <= radius for p in pins) else None


class Evidence:
    def __init__(self, raw, geo):
        self.numbers = defaultdict(list)
        self.areas = defaultdict(list)
        self.routes = defaultdict(list)
        self.geo = geo
        self.count = 0
        self.key = lru_cache(maxsize=150000)(address_key)
        for p in observations(raw, geo):
            self.count += 1
            k = self.key(p.address) if p.address else None
            if k and not k.sub:
                self.numbers[k].append(p)
                self.routes[k.alley, k.street].append(p)
            for alias in set(landmarks(p.address)) | set(landmarks(p.name)):
                self.areas[alias].append(p)

    def local(self, site, pins):
        return [p for p in pins if self.geo.accepts(site, p)]

    def landmark(self, site):
        hits = []
        for alias in sorted(set(landmarks(site.address))):
            local = self.local(site, self.areas.get(alias, []))
            if not local:
                continue
            if len({p.xy for p in local}) < 2 and not any(p.layer == "osm" for p in local):
                continue
            ref = tight(local, 350)
            if not ref:
                return None
            hits.append((alias, ref, local))
        if len(hits) == 1:
            (method, label), ref, local = hits[0]
            return method, ref, local
        return None
