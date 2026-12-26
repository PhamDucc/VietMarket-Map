"""Import prefiltered Overture GeoParquet rows. Keep only public non-contact attributes."""

import gzip
import json
from pathlib import Path

import shapely as sh

from pipelines.hanoi_extract import city_shape


def prepare(path: Path, raw: Path):
    city = city_shape(raw / "vn_34.geojson")
    target = raw / "extra_places.jsonl.gz"
    tmp = target.with_suffix(".part")
    seen = set()
    with gzip.open(path, "rt", encoding="utf8") as stream, gzip.open(tmp, "wt", encoding="utf8") as out:
        for rid, name, address, confidence, category, x, y, source, license in map(json.loads, stream):
            if not (
                rid and source and license and address and confidence >= 0.7 and city.contains(sh.Point(x, y))
            ):
                continue
            key = (round(x, 6), round(y, 6), address.casefold())
            if key in seen:
                continue
            seen.add(key)
            out.write(
                json.dumps(
                    [rid, name or "", address, confidence, category, x, y, source, license],
                    ensure_ascii=False,
                )
                + "\n"
            )
    if seen:
        tmp.replace(target)
    return len(seen)
