import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import place_index as idx
from road_evidence import road_for


class Lookup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        a = Path(temp.name) / "houses.gz"
        b = a.with_name("places.gz")
        with gzip.open(a, "wt", encoding="utf8") as f:
            for n in (12, 16, 38):
                print(json.dumps([f"node/{n}", str(n), "Phố Mẫu", 105.8 + n / 10000, 21]), file=f)
        with gzip.open(b, "wt", encoding="utf8") as f:
            print(
                json.dumps(["way/1", "building", "yes", ["Hoa Sen Tower"], "88", "Phố Mẫu", 105.8, 21]),
                file=f,
            )
        self.p = idx.Places(a, b)

    def find(self, addr):
        return self.p.find({"ten": "SYN", "dia_chi": addr + ", Hà Nội"})

    def test_civic_number(self):
        self.assertEqual(self.find("Số 12 phố Mẫu")[-1], "house_number")

    def test_conflicts(self):
        self.assertIsNone(self.find("Tòa nhà Hoa Sen, số 10 phố Mẫu"))
        self.assertIsNone(self.find("Tòa nhà Hoa Sen, số 88 phố Khác"))

    def test_landmark(self):
        self.assertEqual(self.find("Tầng 8, Tòa nhà Hoa Sen, số 88 phố Mẫu")[-1], "building")

    def test_relative_and_ambiguous(self):
        self.assertIsNone(self.find("Đối diện số 12 phố Mẫu"))
        self.assertIsNone(self.find("12 Phố Khác, số 16 Phố Mẫu"))
        self.assertIsNone(self.find("Số 12 Phố Khác, số 16 Phố Mẫu"))

    def test_duplicates(self):
        a = ["node/1", "5", "Phố A", 105.85, 21]
        self.assertIsNone(idx.one_site([a, a[:-1] + [21.05]]))
        self.assertIsNotNone(idx.one_site([a, a[:-1] + [21.00001]]))

    def test_road(self):
        self.assertEqual(road_for("Số 8, ngõ 63, đường Vũ Trọng Phụng, Hà Nội"), "ngõ 63 vũ trọng phụng")
        self.assertFalse(road_for("Số 2 ngách 8 ngõ 63, đường Vũ Trọng Phụng, Hà Nội"))

    @patch("place_index.gis.locate", return_value="00166")
    def test_bracket(self, locate):
        self.assertAlmostEqual(self.p.interpolate(("14", "mẫu"), [])["lon"], 105.8014)
        for no in ("12", "11", "13", "18", "14a", "14/1"):
            self.assertIsNone(self.p.interpolate((no, "mẫu"), []))
        locate.side_effect = ["00166", "00132"]
        self.assertIsNone(self.p.interpolate(("14", "mẫu"), []))
