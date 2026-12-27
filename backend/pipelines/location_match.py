"""Match an offline, public-directory snapshot without modifying the registry."""

import csv
import json
import math
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import shapely as sh
from shapely.geometry import shape

from app.services.address_parts import fold
from pipelines.location_keys import Address, admin, parse

XY = tuple[float, float]


@dataclass(frozen=True)
class Site:
    sid: str
    name: str
    address: str
    registration: str = ""
    key: Address | None = field(init=False)
    district: tuple[str, str] = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, "key", parse(self.address))
        object.__setattr__(self, "district", admin(self.address))


@dataclass(frozen=True)
class Pin:
    rid: str
    layer: str
    name: str
    address: str
    ward: str
    xy: XY
    score: float
    source: str
    license: str
    batch: int = 0
    observed: str = ""


def read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def snapshot(directory: Path, display: Path) -> tuple[dict[str, Site], dict[str, dict[str, str]]]:
    rows = read(directory)
    sites = {}
    verified = {
        (r["ma_so"].replace("-", ""), fold(r["dia_chi"]))
        for r in rows
        if r["trang_thai_vi_tri"] == "da_duyet_dia_chi" and r["ma_so"]
    }
    for r in rows:
        site = Site(r["site_id"], r["ten"], r["dia_chi"], r["ma_so"].replace("-", ""))
        if r["trang_thai_vi_tri"] == "cung_ma_dia_chi_da_duyet":
            if (site.registration, fold(site.address)) not in verified:
                raise ValueError("Unpaired shadow record")
            continue
        if not site.sid or not site.name or site.sid in sites:
            raise ValueError("Invalid site")
        sites[site.sid] = site
    live = {}
    for r in read(display):
        sid = r["site_id"]
        if (
            sid not in sites
            or sid in live
            or (fold(r["ten"]), fold(r["dia_chi"])) != (fold(sites[sid].name), fold(sites[sid].address))
        ):
            raise ValueError("Stale or duplicated display snapshot")
        live[sid] = r
    if (len(rows), len(sites), len(live)) != (19470, 19468, 8081):
        raise ValueError("Expected the Hanoi 19470/19468/8081 snapshot")
    return sites, live


def meters(a: XY, b: XY) -> float:
    return math.hypot((a[0] - b[0]) * 103960, (a[1] - b[1]) * 110720)


class Geography:
    def __init__(self, raw: Path, sites: dict[str, Site]):
        self.former: dict[str, list[Any]] = defaultdict(list)
        # The second field is the OSM identifier, not a district name.
        for w, _osm_id, wkt in json.loads((raw / "hanoi_historic_wards.json").read_text("utf8")):
            self.former[fold(w)].append(sh.from_wkt(wkt))
        self.districts: dict[str, set[str]] = defaultdict(set)
        for site in sites.values():
            ward, district = site.district
            if ward and district:
                self.districts[ward].add(district)
        self.names: dict[str, str] = {}
        self.current: dict[str, list[str]] = defaultdict(list)
        polygons = []
        for item in json.loads((raw / "hn_126_danso_2025.geojson").read_text("utf-8-sig"))["features"]:
            props = item["properties"]
            code = props["ma_xa"]
            self.names[code] = props["ten"]
            self.current[fold(props["ten"])].append(code)
            polygons.append(shape(item["geometry"]))
        self.codes = list(self.names)
        if len(polygons) != len(self.codes) or len(self.codes) != 126:
            raise ValueError("Expected 126 wards")
        self.tree = sh.STRtree(polygons)

    def ward(self, xy: XY) -> str:
        hits = self.tree.query(sh.Point(*xy), predicate="within")
        return self.codes[hits[0]] if len(hits) == 1 else ""

    def accepts(self, site: Site, p: Pin) -> bool:
        w, d = site.district
        if not w or not p.ward or self.ward(p.xy) != p.ward:
            return False
        if not d:
            return self.current.get(w) == [p.ward]
        polys = self.former.get(w, [])
        return len(polys) == 1 and self.districts.get(w) == {d} and bool(polys[0].contains(sh.Point(*p.xy)))


# Điểm chính hãng không có điểm tin cậy của nguồn nên không dùng để suy ra vị trí công ty.
MATCHED = "layer=? AND verified=0 AND lon IS NOT NULL AND lat IS NOT NULL AND id NOT LIKE 'ATP-%'"


def pins(db: sqlite3.Connection, layer: str) -> list[Pin]:
    return [
        Pin(i, layer, n, a, w, (x, y), s, src, lic, b, t)
        for i, n, a, w, x, y, s, src, lic, b, t in db.execute(
            f"""SELECT id,name,address,ward,lon,lat,score,source,license,batch,observed
                FROM records WHERE {MATCHED} ORDER BY id""",
            (layer,),
        )
    ]


def published(db: sqlite3.Connection, layer: str) -> int:
    """Số điểm của một lớp ghi trong stats lúc dựng tệp; lệch với số đọc được nghĩa là tệp bị thiếu."""
    layers = json.loads(db.execute("SELECT payload FROM stats").fetchone()[0])["layers"]
    skipped = db.execute(
        "SELECT count(*) FROM records WHERE layer=? AND id LIKE 'ATP-%'", (layer,)
    ).fetchone()[0]
    return sum(r["points"] for r in layers if r["key"] == layer) - skipped


def businesses(db: sqlite3.Connection) -> list[Pin]:
    data = pins(db, "business")
    if not data or len(data) != published(db, "business"):
        raise ValueError("Missing business batch")
    return data
