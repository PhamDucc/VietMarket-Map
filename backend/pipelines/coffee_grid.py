import json
from pathlib import Path

from shapely.geometry import mapping, shape

from pipelines.location_match import meters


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
