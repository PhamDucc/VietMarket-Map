import unittest
from pathlib import Path
from unittest.mock import patch

import shapely as sh
from alley_points import Alleys, access_layer, canonical, parse_number

LABEL = "ngõ 12 mẫu"
END = ", Phường Cũ, Quận Mẫu, Thành phố Hà Nội"
LINE = sh.LineString([(105.8, 21.02), (105.801, 21.02)])


def cross(x):
    return sh.LineString([(x, 21.019), (x, 21.02), (x, 21.021)])


class Geo:
    def __init__(self):
        self.roads = {"mẫu": [(1, cross(105.8))], LABEL: [(2, LINE)]}
        self.wards = {"00001": sh.box(105.79, 21, 105.82, 21.04)}

    def regions(self, address):
        return [(99, self.wards["00001"])]

    def nearest(self, key, xy):
        return 0, 2

    def ward(self, x, y):
        return "00001" if sh.contains_xy(self.wards["00001"], x, y) else None


def item(no=5, line=LINE):
    return {
        "site_id": "test",
        "dia_chi": f"Số {no}, Ngõ 12 phố Mẫu" + END,
        "location": {
            "method": "alley",
            "tier": "R",
            "label": LABEL,
            "wkt": line.wkt,
            "osm_ids": ["way/2"],
            "ward_code": "00001",
        },
    }


class AlleyTests(unittest.TestCase):
    def setUp(self):
        self.geo = Geo()

    def index(self, *pairs):
        with patch(
            "alley_points.rows",
            return_value=[
                [f"node/{i}", str(n), LABEL, 105.8 + x, 21.02001]
                for i, (n, x) in enumerate(pairs, 1)
            ],
        ):
            return Alleys(self.geo, Path("."))

    def test_hierarchy(self):
        self.assertEqual(canonical("Ngách 4 ngõ 12 đường Mẫu"), "ngách 12/4 mẫu")
        self.assertEqual(parse_number(item("7A")["dia_chi"], LABEL), "7a")
        for text in (
            "Số 7-9 ngõ 12 Mẫu",
            "Số 7 ngách 4 ngõ 12 Mẫu",
            "Số 7 ngõ 12 phố Khác",
            "Số 7 ngõ 21 Mẫu",
            "Lô 7 ngõ 12 Mẫu",
        ):
            self.assertIsNone(parse_number(text + END, LABEL))
        self.assertIsNone(parse_number("Số 8 Lý Thường Kiệt" + END, "lý thường kiệt"))

    def test_exact_requires_consistent_region_and_way(self):
        index = self.index((5, 0.0002))
        self.assertEqual(index.estimate(item())["method"], "alley_number")
        for key, val in [
            ("ward_code", "99999"),
            ("osm_ids", ["way/12"]),
            ("tier", "A"),
        ]:
            row = item()
            row["location"][key] = val
            self.assertIsNone(index.estimate(row))
        self.assertIsNone(self.index((5, 0.0002), (5, 0.0009)).estimate(item()))
        self.assertIsNone(index.estimate(item("5A")))
        self.assertIsNone(index.estimate(dict(item(), dia_chi="Số 5 ngõ 12 Mẫu")))

    def test_conflicting_duplicate_anchors(self):
        self.geo.ward = lambda x, y: "00001" if x < 105.80025 else "00002"
        self.assertIsNone(self.index((5, 0.0002), (5, 0.0003)).estimate(item()))
        self.assertIsNone(self.index((9, 0.0002), (9, 0.0003)).estimate(item()))

    def test_bracket_and_holdout(self):
        index = self.index((3, 0.0001), (5, 0.00021), (7, 0.0003))
        p = index.estimate(item(), ignore="5")
        self.assertEqual(p["method"], "alley_interpolation")
        self.assertEqual(p["osm_ids"], ["node/1", "node/3"])
        self.assertAlmostEqual(sh.from_wkt(p["wkt"]).x, 105.8002)
        self.assertIsNone(index.estimate(item(9)))
        self.assertIsNone(self.index((3, 0.0003), (7, 0.0001)).estimate(item()))

    def test_mouth_and_reverse(self):
        index = self.index((9, 0.00045))
        for line in [LINE, sh.reverse(LINE)]:
            p = index.estimate(item(line=line))
            self.assertEqual(p["method"], "alley_mouth_estimate")
            self.assertAlmostEqual(sh.from_wkt(p["wkt"]).x, 105.80025)
            self.assertIn("way/1", p["osm_ids"])
        self.assertIsNone(index.estimate(item(6)))
        self.assertIsNone(self.index().estimate(item()))

    def test_real_numbered_branch(self):
        self.geo.roads["ngách 12/9 mẫu"] = [
            (5, sh.LineString([(105.80045, 21.02), (105.80045, 21.021)]))
        ]
        pred = self.index().estimate(item())
        self.assertEqual(pred["reason"], "noi_suy_dau_ngo_va_ngach")
        self.assertEqual(pred["osm_ids"], ["way/1", "way/5"])
        self.assertIsNone(self.index().estimate(item(9)))

    def test_mouth_must_be_unambiguous(self):
        for xs in [[], [105.8004], [105.8, 105.801]]:
            self.geo.roads["mẫu"] = [(i, cross(x)) for i, x in enumerate(xs)]
            index = self.index((9, 0.00045))
            self.assertIsNone(index.entrance(LABEL, LINE.wkt))
            self.assertIsNone(index.estimate(item()))

    def test_trunk_stops_at_first_fork(self):
        fork = sh.MultiLineString(
            [
                LINE,
                [(105.801, 21.02), (105.802, 21.021)],
                [(105.801, 21.02), (105.802, 21.019)],
            ]
        )
        self.assertIsNotNone(self.index((9, 0.00045)).estimate(item(line=fork)))
        self.assertIsNone(self.index((9, 0.0011)).estimate(item(line=fork)))
        split = sh.MultiLineString([LINE, [(105.8011, 21.02), (105.802, 21.02)]])
        self.assertIsNone(self.index().entrance(LABEL, split.wkt))

    def test_entrances_are_separate_and_grouped(self):
        index = self.index()
        a = item()
        b = dict(item(7), site_id="b")
        props = access_layer(index, [a, b])["features"][0]["properties"]
        self.assertEqual(props["site_ids"], ["b", "test"])
        self.assertEqual(props["precision"], "alley_entrance_only")
        self.assertFalse(props["verified"])
        self.assertIsNone(index.estimate(a))
        with self.assertRaises(ValueError):
            access_layer(index, [a, a])

    def test_no_interpolation_across_ward_gap(self):
        self.geo.wards["00001"] = self.geo.wards["00001"].difference(
            sh.box(105.80014, 21.01, 105.80016, 21.03)
        )
        self.assertIsNone(self.index((3, 0.0001), (7, 0.0003)).estimate(item()))
