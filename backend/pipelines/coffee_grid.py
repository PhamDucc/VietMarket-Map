"""Lưới 250 m phường Cầu Giấy. Chạy riêng tệp này để có lưới khi máy chưa có gói phân tích đầy đủ."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from shapely.geometry import mapping, shape

from pipelines.coffee_confidence import explain
from pipelines.coffee_holdout import validate
from pipelines.coffee_input import osm_points
from pipelines.coffee_score import score
from pipelines.load.common import DATA_DIR
from pipelines.location_match import Geography, meters


def grid(root: Path, anchors):
    features = json.loads((root / "exports/hanoi/luoi_250m.geojson").read_text("utf-8-sig"))["features"]
    cells = []
    for feature in features:
        r = feature["properties"]
        geom = shape(feature["geometry"])
        point = geom.representative_point()
        distances = [(round(meters((point.x, point.y), (a["x"], a["y"]))), a) for a in anchors]
        cells.append(
            dict(
                id=r["cell_id"],
                area=r["area_m2"],
                geometry=mapping(geom.simplify(0.00001)),
                x=point.x,
                y=point.y,
                other=r["other_cafes"],
                near=sum(d <= 400 for d, a in distances),
                school=min((d for d, a in distances if a["category"] == "education"), default=None),
                nearest=[dict(a, distance=d) for d, a in sorted(distances, key=lambda t: t[0])[:3]],
            )
        )
    return cells


def build(root: Path = DATA_DIR) -> dict:
    """Ghi processed/coffee_grid.json: cùng cách tính với coffee_sync, không cần các tệp SQLite."""
    _, anchors = osm_points(root, Geography(root / "raw", {}))
    cells = explain(score(grid(root, anchors)))
    report = dict(cells=cells, holdout=validate(root, cells))
    target = root / "processed/coffee_grid.json"
    with TemporaryDirectory(dir=target.parent) as tmp:
        path = Path(tmp) / target.name
        path.write_text(
            json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf8"
        )
        path.replace(target)
    return report


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    result = build()
    print(len(result["cells"]), "ô ·", result["holdout"])
