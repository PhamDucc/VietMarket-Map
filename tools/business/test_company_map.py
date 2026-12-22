import gzip
import json
import tempfile
import unittest
from pathlib import Path

import shapely as sh
from company_map import (
    Matcher,
    anchors,
    number_keys,
    number_landmark,
    numbered_lanes,
    road_keys,
)
from historic_wards import polygon
from location_checks import grade


class OfflineMapTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        raw = Path(folder.name)
        self.area = sh.box(105.78, 21, 105.82, 21.05)
        feature = {
            "geometry": json.loads(sh.to_geojson(self.area)),
            "properties": {"ma_xa": "00001", "ten": "Phường Mới"},
        }
        (raw / "hn_126_danso_2025.geojson").write_text(json.dumps({"features": [feature]}), "utf8")
        (raw / "hanoi_historic_wards.json").write_text(json.dumps([["phuong cu", 99, self.area.wkt]]), "utf8")

        def save(name, items):
            with gzip.open(raw / f"hanoi_{name}.jsonl.gz", "wt", encoding="utf8") as f:
                for r in items:
                    print(json.dumps(r), file=f)

        save(
            "roads",
            [
                [1, "Phố Mẫu", "residential", "LINESTRING (105.77 21.02,105.84 21.02)"],
                [2, "Ngõ 20 Mẫu", "residential", "LINESTRING (105.8008 21.02,105.8008 21.022)"],
            ],
        )
        save(
            "addresses",
            [[f"node/{n}", str(n), "Phố Mẫu", 105.8 + (n - 12) * 0.0001, 21.0201] for n in (12, 16)],
        )
        save(
            "landmarks", [["way/9", "building", "yes", ["Tòa nhà Hoa Sen"], "12", "Phố Mẫu", 105.8, 21.0201]]
        )
        self.m = Matcher(raw)
        self.geo = self.m.geo

    def locate(self, text, ward="Cũ"):
        addr = f"{text}, Phường {ward}, Quận Mẫu, Thành phố Hà Nội"
        return self.m.match({"dia_chi": addr, "trang_thai_vi_tri": "chua_co_diem"}, None)

    def test_real_number_and_scope(self):
        self.assertEqual(self.locate("Số 12 Phố Mẫu")["tier"], "A")
        for status in ("cung_ma_dia_chi_da_duyet", "da_duyet_dia_chi", "thieu_dia_chi"):
            self.assertIsNone(self.m.match({"trang_thai_vi_tri": status}, None))
        self.assertIsNone(self.locate("Số 12 Phố Mẫu", "Khác"))
        self.assertEqual(self.locate("Tòa nhà Hoa Sen, Số 60 Phố Mẫu")["tier"], "C")
        self.assertEqual(self.locate("Số 12A Phố Mẫu")["tier"], "N")

    def test_no_shortcuts(self):
        for a in [
            "số 1 phố Mẫu và số 2 phố Mẫu",
            "12-14 Phố Mẫu",
            "Tầng 12, Tòa nhà Mẫu",
            "Đối diện số 12 Phố Mẫu",
        ]:
            self.assertFalse(number_keys(a))
        self.assertNotIn(("20", "mẫu"), number_keys("Số 8 ngõ 20 Phố Mẫu"))
        self.assertEqual(road_keys("Số 8 ngõ 20 Phố Mẫu", [])[0], "ngõ 20 mẫu")
        result = self.locate("Số 8 ngõ 20 Phố Mẫu")
        self.assertEqual(result["tier"], "R")
        self.assertEqual(sh.from_wkt(result["wkt"]).geom_type, "LineString")

    def test_interpolation(self):
        self.assertEqual(self.locate("Số 14 Phố Mẫu")["tier"], "I")
        self.assertEqual(self.locate("Số 18 Phố Mẫu")["reason"], "noi_suy_co_moc_ngo")
        for no in ("14a", "12", "13", "24", "14/3"):
            self.assertIsNone(anchors(self.m.numbers, (no, "mẫu"), self.area, self.geo))
        self.assertIsNone(
            anchors(self.m.numbers, ("14", "mẫu"), sh.box(105.799, 21, 105.8003, 21.05), self.geo)
        )
        self.assertIsNone(number_landmark(self.m.numbers, ("12", "mẫu"), self.area, self.geo))
        self.assertFalse(list(numbered_lanes({"ngõ 1 phố khác": []})))

    def test_grading(self):
        opts = dict(
            state="trong_ranh",
            exact=True,
            clustered=True,
            distance=60,
            conflict=False,
            same_street=True,
            previous=False,
        )
        for overrides, expected in [
            ({}, "A"),
            ({"distance": 61}, "B"),
            ({"distance": 151}, "C"),
            ({"previous": True}, "C"),
            ({"clustered": False}, "C"),
            ({"state": "lech_ranh"}, "C"),
            ({"conflict": True}, "C"),
        ]:
            self.assertEqual(grade(**(opts | overrides))[0], expected)

    def test_invalid_ring(self):
        with self.assertRaises(ValueError):
            polygon([sh.LineString([(0, 0), (0, 1)])])
