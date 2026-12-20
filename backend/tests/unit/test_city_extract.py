import gzip
import json

import pytest
import shapely
from shapely.geometry import LineString, box, mapping

from pipelines.hanoi_extract import clipped_line, extract
from pipelines.hanoi_import import rows


def test_crossings_and_tangency():
    area = box(1, 1, 2, 2)
    clipped = clipped_line(area, LineString([(0, 1.5), (3, 1.5)]))
    assert clipped.geom_type == "MultiLineString" and clipped.length == 1
    assert clipped_line(area, LineString([(0, 0), (1, 1)])) is None
    assert clipped_line(area, LineString([(0, 0), (0, 1)])) is None


def test_import_rejects_malformed_layers(tmp_path):
    file = tmp_path / "layer.gz"
    with gzip.open(file, "wt", encoding="utf8") as f:
        f.write("[1,2]\n")
    with pytest.raises(ValueError):
        list(rows(file, 5))


def test_osm_pipeline_smoke(tmp_path):
    pytest.importorskip("osmium")
    shape = box(105.77, 21.01, 105.8, 21.05)
    feature = {"type": "Feature", "geometry": mapping(shape), "properties": {"ma_tinh": "01"}}
    (tmp_path / "vn_34.geojson").write_text(json.dumps({"features": [feature]}), encoding="utf8")
    src = tmp_path / "synthetic.osm"
    src.write_text(
        """<osm version="0.6" generator="test">
    <node id="1" lat="21.02" lon="105.70"/>
    <node id="2" lat="21.02" lon="105.85"/>
    <node id="3" lat="21.02" lon="105.78"><tag k="amenity" v="cafe"/></node>
    <node id="4" lat="21.02" lon="105.65"><tag k="office" v="company"/></node>
    <way id="10"><nd ref="1"/><nd ref="2"/><tag k="highway" v="service"/><tag k="service" v="alley"/></way>
    </osm>""",
        encoding="utf8",
    )
    extract(src, tmp_path)
    (road,) = rows(tmp_path / "hanoi_roads.jsonl.gz", 8)
    assert road[6] == "alley"
    assert shapely.from_wkt(road[7]).length == pytest.approx(0.03)
    assert list(rows(tmp_path / "hanoi_pois.jsonl.gz", 5)) == [["node/3", None, "cafe", 105.78, 21.02]]
