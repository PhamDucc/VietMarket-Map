"""Supplement missing historical polygons for local academic use only; do not distribute GADM data."""

import json
import re
from collections import defaultdict
from copy import copy
from functools import lru_cache
from zipfile import ZipFile

import shapely as sh
from shapely.geometry import shape

from app.services.address_parts import fold
from pipelines.ward_constraints import boundary


def key(ward, district):
    return fold(ward).replace(" ", ""), re.sub(r"^(quan|huyen|thi xa) ", "", fold(district)).replace(" ", "")


class Historic:
    def __init__(self, base, path):
        self.base = base
        self.codes = base.codes
        self.tree = base.tree
        self.ward = lru_cache(maxsize=190000)(base.ward)
        self.index = defaultdict(list)
        if path.is_file():
            with ZipFile(path) as z:
                for row in json.loads(z.read("gadm41_VNM_3.json"))["features"]:
                    p = row["properties"]
                    if p["NAME_1"] != "HàNội":
                        continue
                    poly = shape(row["geometry"])
                    if poly.is_valid and not poly.is_empty:
                        sh.prepare(poly)
                        self.index[key(p["TYPE_3"] + p["NAME_3"], p["NAME_2"])].append(poly)
        self.bound = lru_cache(maxsize=2000)(self._bound)

    def _bound(self, district):
        original = boundary(self.base, district)
        if original is not None:
            return original
        w, d = district
        if not w or not d:
            return None
        options = self.index.get(key(w, d), [])
        return options[0] if len(options) == 1 else None

    def accepts(self, site, p):
        poly = self.bound(site.district)
        return bool(
            poly is not None and p.ward and self.ward(p.xy) == p.ward and poly.contains(sh.Point(p.xy))
        )


def supplement(roads, raw):
    other = copy(roads)
    other.geo = Historic(roads.geo, raw / "gadm41_VNM_3.json.zip")
    return other
