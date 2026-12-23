import unittest
from types import SimpleNamespace

import shapely as sh
from urban_address import direct, numbers_index, urban_key


class UrbanAddressTests(unittest.TestCase):
    def test_units_and_house_suffix(self):
        for text in (
            "Tầng 2, Tòa nhà Mẫu, Số 012A, Đường Láng Hạ",
            "Gian hàng 5, 12A,, phố Láng Hạ",
            "Phòng 3 số 12A Láng Hạ, Phường Thành Công",
        ):
            self.assertEqual(urban_key(text), ("12a", "láng hạ"), text)
        self.assertEqual(urban_key("Số 5, Xã Đàn, Phường Nam Đồng"), ("5", "xã đàn"))

    def test_reject_ambiguous(self):
        for text in (
            "Tầng 3, Ngõ 12 Láng Hạ",
            "Ngách 5/8, 12 Láng Hạ",
            "Số 10-12 Láng Hạ",
            "Số 12, Tòa nhà ABC, Láng Hạ",
            "Lô 15, 12 Láng Hạ",
            "Số 8 Láng Hạ, số 12 Kim Mã",
            "Phòng 310, Tầng 4, Tòa nhà 28 Láng Hạ",
            "12/5 Láng Hạ",
            "Căn 12 Láng Hạ",
            "Đối diện 12 Láng Hạ",
            "12 và 14 Láng Hạ",
            "Tầng 4, số 12 Láng Hạ và số 1 Thái Hà",
            "Số 12, 14 Láng Hạ",
            "Tầng 5 Số 302, Phố Huế",
            "Tầng 5, Số 302, Phố Huế",
            "Tòa nhà 12 Bà Triệu, 14 Lý Thường Kiệt",
            "Văn phòng 54 Liễu Giai, 56 Liễu Giai",
        ):
            self.assertIsNone(urban_key(text), text)

    def test_identity_and_spatial_checks(self):
        k = ("12a", "láng hạ")
        p = ["way/1", "012A", "Láng Hạ", 105.81, 21.01]
        p2 = ["way/2", "12A", "Láng Hạ", 105.811, 21.01]
        geo = SimpleNamespace(ward=lambda *xy: "00001", nearest=lambda *args: (10, 1))
        matcher = SimpleNamespace(
            geo=geo, numbers={("012a", k[1]): [p], k: [p2]}, landmarks={}
        )
        region = sh.box(105.80, 21, 105.82, 21.02)
        numbers = numbers_index(matcher)
        addr = "Tòa nhà Sky City Tower A, 12A Láng Hạ"
        self.assertIsNone(direct(matcher, numbers, addr, k, region))
        matcher.landmarks["way/1"] = ["way/1", "building", "yes", ["Sky City Tower A"]]
        self.assertEqual(
            direct(matcher, numbers, addr, k, region)["osm_ids"], ["way/1"]
        )
        self.assertIsNone(
            direct(matcher, numbers, "Tòa nhà Sky City Tower B, 12A Láng Hạ", k, region)
        )
        self.assertIsNone(
            direct(matcher, {k: [p]}, addr.replace("Tower A", "Tower B"), k, region)
        )
        geo.nearest = lambda *args: (130, 1)
        self.assertIsNone(direct(matcher, numbers, addr, k, region))
        self.assertIsNone(direct(matcher, numbers, addr, k, sh.box(0, 0, 1, 1)))
