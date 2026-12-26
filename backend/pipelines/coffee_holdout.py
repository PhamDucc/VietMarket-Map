import json
import math


def validate(root, cells):
    sample = json.loads((root / "exports/hanoi/mau_chuoi.geojson").read_text("utf-8-sig"))["features"]
    ranked = [c for c in cells if c["score"] is not None]
    info = json.loads((root / "exports/hanoi/doi_chieu_chuoi.json").read_text("utf-8-sig"))
    if (
        len(cells) != info["cells"]
        or len({s["properties"]["osm_id"] for s in sample}) != info["held_out"]
        or len(sample) != info["held_out"]
        or sum(c["other"] for c in cells) != info["observations"]["other_cafes"]
    ):
        raise ValueError("Mismatched chain export")
    cutoff = ranked[math.ceil(len(ranked) * 0.2) - 1]["score"] if ranked else 101
    top = [c for c in ranked if c["score"] >= cutoff]
    keys = {c["id"] for c in top}
    if not sample or not {f["properties"]["cell_id"] for f in sample} <= {c["id"] for c in cells}:
        raise ValueError("Invalid holdout")
    hits = sum(f["properties"]["cell_id"] in keys for f in sample)
    return dict(
        hits=hits,
        sample=len(sample),
        top=len(keys),
        ranked=len(ranked),
        area_pct=round(100 * sum(c["area"] for c in top) / sum(c["area"] for c in cells), 2),
        hit_pct=round(100 * hits / len(sample), 2),
    )
