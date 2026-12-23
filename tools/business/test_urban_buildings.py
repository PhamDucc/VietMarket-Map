import unittest
from types import SimpleNamespace

import shapely as sh
from urban_buildings import building_reference


class BuildingTests(unittest.TestCase):
    def setUp(self):
        self.region = sh.box(105.70, 21, 105.90, 21.1)
        obj = [
            "way/924724292",
            "building",
            "yes",
            ["Century Tower"],
            "",
            "",
            105.81,
            21.02,
        ]
        self.geo = SimpleNamespace(
            ward=lambda *xy: "00001", nearest=lambda *args: (42, 2)
        )
        self.matcher = SimpleNamespace(geo=self.geo, landmarks={obj[0]: obj})

    def match(self, text):
        return building_reference(self.matcher, text, self.region)

    def test_exact_shared_building(self):
        result = self.match("Tầng 5, tòa nhà Century Tower, số 458 phố Minh Khai")
        self.assertEqual(result["tier"], "C")
        self.assertEqual(result["osm_ids"], ["way/924724292"])
        self.assertEqual(result["street_id"], 2)

    def test_ambiguous_or_changed_identity(self):
        for bad in (
            "số 458A Minh Khai",
            "ngõ 458 Minh Khai",
            "số 3, số 458 Minh Khai",
            "số 445-458 Minh Khai",
            "số 458 Kim Mã",
            "Phòng 458 Minh Khai",
        ):
            self.assertIsNone(self.match("Century Tower, " + bad), bad)
        self.assertIsNone(self.match("Tòa nhà khác, số 458 Minh Khai"))
        obj = next(iter(self.matcher.landmarks.values()))
        obj[4] = "459"
        self.assertIsNone(self.match("Century Tower, 458 Minh Khai"))
        obj[4] = ""
        obj[3] = ["Century Tower 2"]
        self.assertIsNone(self.match("Century Tower, 458 Minh Khai"))

    def test_location_conflict(self):
        text = "Century Tower, 458 Minh Khai"
        self.geo.nearest = lambda *args: (121, 1)
        self.assertIsNone(self.match(text))
        self.geo.nearest = lambda *args: (12, 1)
        self.region = sh.box(105, 20, 105.1, 20.1)
        self.assertIsNone(self.match(text))
