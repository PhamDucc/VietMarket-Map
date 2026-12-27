"""Lưới Cầu Giấy: dựng khi chỉ có dữ liệu OSM, và API chọn đúng nguồn. Dữ liệu trong tệp này là TỔNG HỢP."""

import gzip
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import coffee_cache
from pipelines import coffee_grid, coffee_input

URL = "/api/v1/coffee/grid"


class OneWard:
    def __init__(self, raw, sites):
        pass

    def ward(self, xy):
        return "00166" if 105.7 < xy[0] < 105.9 else ""


def square(i: int, cafes: int) -> dict:
    x, y, d = 105.79 + i * 0.01, 21.03, 0.0024
    ring = [[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]
    return dict(
        type="Feature",
        properties=dict(cell_id=f"00166-{i}-1", area_m2=62500, other_cafes=cafes),
        geometry=dict(type="Polygon", coordinates=[ring]),
    )


@pytest.fixture
def root(tmp_path, monkeypatch):
    for name in ("raw", "processed", "exports/hanoi"):
        (tmp_path / name).mkdir(parents=True)
    rows = [
        ("n1", "Trường mẫu", "education", 105.7912, 21.0312),
        ("n2", "", "office", 105.7913, 21.0312),
        ("n3", "Quán mẫu", "cafe", 105.7912, 21.0312),
        ("n4", "Ngoài vùng", "office", 106.5, 21.0312),
    ]
    with gzip.open(tmp_path / "raw/hanoi_pois.jsonl.gz", "wt", encoding="utf8") as fd:
        fd.writelines(json.dumps(r) + "\n" for r in rows)
    chain = dict(properties=dict(osm_id="n9", cell_id="00166-0-1"))
    out = tmp_path / "exports/hanoi"
    (out / "luoi_250m.geojson").write_text(json.dumps(dict(features=[square(0, 1), square(1, 0)])), "utf8")
    (out / "mau_chuoi.geojson").write_text(json.dumps(dict(features=[chain])), "utf8")
    info = dict(cells=2, held_out=1, observations=dict(other_cafes=1))
    (out / "doi_chieu_chuoi.json").write_text(json.dumps(info), "utf8")
    monkeypatch.setattr(coffee_grid, "Geography", OneWard)
    monkeypatch.setattr(coffee_cache, "DATA_DIR", tmp_path)
    return tmp_path


def test_points_keep_cafes_apart_from_anchors(root):
    points, anchors = coffee_input.osm_points(root, OneWard(None, {}))
    assert [p["id"] for p in points] == ["n3"]
    assert [a["name"] for a in anchors] == ["Trường mẫu", "office"]


def test_grid_needs_only_the_osm_files(root):
    api = TestClient(app)
    assert api.get(URL).status_code == 503
    coffee_grid.build(root)
    body = api.get(URL).json()
    assert body["total"] == 2 and body["holdout"]["sample"] == 1
    near, empty = body["cells"]
    assert (near["id"], near["near"], near["other"], near["score"]) == ("00166-0-1", 2, 1, 60)
    # Ô không có điểm hút khách: để trống điểm, không ghi 0
    assert empty["score"] is None and empty["confidence"] == "Thiếu điểm hút khách"


def test_filters_keep_the_total(root):
    coffee_grid.build(root)
    body = TestClient(app).get(URL, params={"school_m": 200}).json()
    assert [c["id"] for c in body["cells"]] == ["00166-0-1"] and body["total"] == 2


def test_full_package_wins_over_the_grid_file(root):
    coffee_grid.build(root)
    (root / "processed/coffee.json").write_text(json.dumps(dict(cells=[], holdout={})), "utf8")
    assert TestClient(app).get(URL).json()["total"] == 0


def test_gap_uses_vietnamese_decimals():
    from pipelines.coffee_gap import gap

    text = gap({"count": 179, "area": 3.925, "population": 74516, "uncertain": 55})
    assert text.startswith("45,6 điểm/km² · 24,0 điểm/10.000 dân.")
