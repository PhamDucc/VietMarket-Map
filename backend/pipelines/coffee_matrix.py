from collections import Counter
from pathlib import Path
from typing import Any

from app.services.weight_stability import weight_stability
from pipelines.location_match import read


def matrix(root: Path, index, points, uncertain):
    original = read(root / "exports/hanoi/ma_tran_126.csv")
    raw = Counter(p["ward"] for p in points if p["source"] == "market")
    rows: list[dict[str, Any]] = []
    areas = []
    for r in original:
        code = r["ma_xa"]
        n = len(index[code])
        row = dict(
            code=code,
            name=r["ten"],
            count=n,
            osm=int(r["cafe"]),
            raw=raw[code],
            uncertain=sum(p["id"] in uncertain for p in index[code]),
            population=int(r["dan_so_2025"]),
            area=float(r["km2"]),
            education=int(r["giao_duc"]),
            office=int(r["van_phong"]),
            transit=int(r["giao_thong"]),
        )
        rows.append(row)
        areas.append(
            dict(
                geo_code=code,
                name=r["ten"],
                area_km2=row["area"],
                population=row["population"],
                n_cafe=n or None,
                n_education=row["education"],
                n_office=row["office"],
                n_transit=row["transit"],
                demand_index=None,
            )
        )
    if len({r["code"] for r in rows}) != 126 or sum(r["count"] for r in rows) != sum(
        map(len, index.values())
    ):
        raise ValueError("Missing ward")
    stability = weight_stability(areas)
    ranks = {w["geo_code"]: w["rank"] for w in stability["rows"]}
    return [dict(r, rank=ranks.get(r["code"])) for r in rows], stability
