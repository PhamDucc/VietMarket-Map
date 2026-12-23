"""Small synthetic Hanoi geometries. Uses no local PBF or provider."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import shapely as sh
from address_reuse import footprint_number, simple
from footprint_index import Footprints
from lane_quality import supported
from local_brackets import consistent
from recover_lane import district_number, guide_only, resolve
from short_lane import representative


class NavigationTest(unittest.TestCase):
    def setUp(self):
        self.area = sh.box(105.78, 21.02, 105.79, 21.03)
        self.line = sh.LineString(
            [(105.782, 21.025), (105.7822, 21.025), (105.7822, 21.0254)]
        )
        self.start = self.line.coords[0]
        self.label = "ngõ 12 phố mới"
        self.route = {"label": self.label, "wkt": self.line.wkt}
        self.geo = SimpleNamespace(
            wards={"A": self.area},
            roads={self.label: [(1, self.line)]},
            ward=lambda *_: "A",
        )
        self.graph = SimpleNamespace(geo=self.geo, houses={}, aliases={})

    def test_recovery_requires_no_literal_alias(self):
        self.graph.hint = lambda *_: "ngách 12/3 kim mã"
        addr = "Số 9 ngách 123 Kim Mã, Phường Kim Mã, Quận Ba Đình"
        self.assertEqual(
            resolve(addr, self.graph, self.area), ("9", "ngách 12/3 kim mã", True)
        )
        self.graph.aliases["ngách 123 kim mã"] = {self.label}
        self.assertIsNone(resolve(addr, self.graph, self.area))
        self.assertEqual(
            resolve(addr.replace("123", "12/3"), self.graph, self.area),
            ("9", "ngách 12/3 kim mã", False),
        )

    def test_same_ward_name_requires_district_and_unique_tag(self):
        self.assertTrue(guide_only("Tầng 5 Số 302, Ngõ 9 Liễu Giai"))
        self.assertTrue(guide_only("Tầng 5, Số 302, Ngõ 9 Liễu Giai"))
        self.assertFalse(guide_only("Tầng 7, Số 17, Ngõ 84 Ngọc Khánh"))
        address = "Tầng 2, Số 8, ngõ 12, tổ 3, phố Kim Mã, Phường Mẫu, Quận Ba Đình"
        self.assertEqual(
            resolve(address, self.graph, self.area), ("8", "ngõ 12 kim mã", False)
        )
        plain = "Số 8, ngõ 12 Kim Mã, Phường Mẫu, Quận Ba Đình"
        regions = [(1, self.area), (2, sh.box(105.7, 21, 105.72, 21.01))]
        label = "ngõ 12 kim mã"
        self.graph.houses[label] = {"8": [("node/23", *self.start)]}
        self.geo.nearest = lambda *_: (2, 1)
        self.geo.roads[label] = [(1, self.line)]
        self.graph.aliases[label] = {"missing"}
        self.assertIsNone(
            district_number(plain, self.graph, regions, {"A": "Phường Ba Đình"})
        )
        self.graph.aliases[label] = {label}
        names = {"A": "Phường Ba Đình"}
        self.assertEqual(
            district_number(plain, self.graph, regions, names)[1]["historic_id"], 1
        )
        self.assertIsNone(
            district_number(plain, self.graph, regions, {"A": "Phường Mẫu"})
        )
        self.assertIsNone(
            district_number(plain, self.graph, regions + [(3, self.area)], names)
        )
        self.graph.houses[label]["8"].append(("node/33", *self.start))
        self.assertIsNone(district_number(plain, self.graph, regions, names))

    def test_no_bracket_extrapolation_or_reversed_order(self):
        obs = {2: ("a", 50), 10: ("b", 20)}
        self.assertTrue(consistent(obs, set(), 2, 6, 10))
        self.assertFalse(consistent(obs, set(), 2, 12, 10))
        obs[12] = ("c", 70)
        self.assertFalse(consistent(obs, set(), 2, 6, 10))
        self.assertFalse(
            supported(
                self.graph,
                self.route,
                {
                    "wkt": "POINT(105.782 21.025)",
                    "label": "6 road",
                    "method": "alley_interpolation",
                    "osm_ids": ["way/1", "way/2"],
                },
                self.area,
            )
        )

    def test_midpoint_follows_full_lane(self):
        xy = representative(self.graph, self.route, self.area, "A", self.start)
        self.assertAlmostEqual(xy[0], 105.7822)
        self.assertGreater(xy[1], 21.025)
        self.assertIsNone(representative(self.graph, self.route, self.area, "A", None))
        self.geo.roads[self.label].append(
            (2, sh.LineString([self.start, (105.77, 21.025)]))
        )
        self.assertIsNone(
            representative(self.graph, self.route, self.area, "A", self.start)
        )

    def test_polygon_number_needs_a_single_outline_and_nearby_nodes(self):
        self.assertFalse(simple("Tòa B, số 7 Kim Mã, Phường Kim Mã, Quận Ba Đình"))
        addr = "Số 7 Kim Mã, Phường Kim Mã, Quận Ba Đình"
        geom = sh.box(105.782, 21.025, 105.7822, 21.0252)
        buildings = SimpleNamespace(by_id={"way/123": geom})
        points = [
            ("way/123", "7", "kim mã", 105.7821, 21.0251),
            ("node/99", "7", "kim mã", 105.78211, 21.02511),
        ]
        self.geo.nearest = lambda *_: (20, 1234)
        matcher = SimpleNamespace(geo=self.geo, numbers={("7", "kim mã"): points})
        self.assertEqual(
            footprint_number(addr, matcher, buildings, self.area)["tier"], "C"
        )
        points.append(("node/1", "7", "kim mã", 105.788, 21.026))
        self.assertIsNone(footprint_number(addr, matcher, buildings, self.area))
        points[-1] = ("way/456", "7", "kim mã", 105.7821, 21.0251)
        buildings.by_id["way/456"] = geom
        self.assertIsNone(footprint_number(addr, matcher, buildings, self.area))

    def test_partial_tags_and_empty_numbers(self):
        with patch(
            "footprint_index.rows",
            return_value=[
                ("way/1", None, None, sh.MultiPolygon([self.area]).wkt),
                ("node/2", "Số 07", None, "POINT(105.782 21.025)"),
            ],
        ):
            index = Footprints(None, {})
        self.assertEqual(len(index.polygons), 1)
        self.assertEqual(index.numbers[0][1], "7")
