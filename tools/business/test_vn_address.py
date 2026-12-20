"""Unit test cho tools/business/vn_address.py (dữ liệu giả, chạy ngoại tuyến)."""

import sys
import unicodedata
import unittest
from pathlib import Path

_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import vn_address as va  # noqa: E402


class TestVnAddress(unittest.TestCase):
    def test_street_key_nfc_nfd_and_prefixes(self) -> None:
        nfd = unicodedata.normalize("NFD", "Phố Duy Tân")
        self.assertEqual(va.street_key(nfd), "duy tân")
        self.assertEqual(va.street_key("Đường Duy Tân"), "duy tân")
        self.assertEqual(va.street_key("Đ. Duy Tân"), "duy tân")
        self.assertEqual(va.street_key("Đ.Duy Tân"), "duy tân")
        self.assertEqual(va.street_key("  Đường phố   Cầu Giấy  "), "cầu giấy")

    def test_street_key_tone_normalization_and_qu_preserved(self) -> None:
        self.assertEqual(va.street_key("Phố Yên Hoà"), "yên hòa")
        self.assertEqual(va.street_key("Phố Yên Hòa"), "yên hòa")
        self.assertEqual(va.street_key("Đường Thuỷ Lợi"), "thủy lợi")
        self.assertEqual(va.street_key("Đường Thuỵ Khuê"), "thụy khuê")
        self.assertEqual(va.street_key("Phố Hoả Lò"), "hỏa lò")
        self.assertEqual(va.street_key("Đường Khoẻ"), "khỏe")
        self.assertEqual(va.street_key("Phố Lê Quý Đôn"), "lê quý đôn")
        self.assertEqual(va.street_key("Phố Trần Quý Kiên"), "trần quý kiên")
        self.assertEqual(va.street_key("Đường Hoàng Quốc Việt"), "hoàng quốc việt")

    def test_street_key_preserves_special_names_alleys_and_numeric_street(self) -> None:
        self.assertEqual(va.street_key("Phố Xã Đàn"), "xã đàn")
        self.assertEqual(va.street_key("Đường Đội Cấn"), "đội cấn")
        self.assertEqual(va.street_key("Đ.Lý Thường Kiệt"), "lý thường kiệt")
        self.assertEqual(va.street_key("ngõ 9, phố Liễu Giai"), "ngõ 9 liễu giai")
        self.assertEqual(va.street_key("ngách 5, ngõ 9 phố Liễu Giai"), "ngách 5 ngõ 9 liễu giai")
        self.assertEqual(va.street_key("Đường 70"), "đường 70")

    def test_address_keys_standard_and_special_streets(self) -> None:
        self.assertEqual(va.address_keys("Số nhà 25A đường Duy Tân, Hà Nội"), [("25a", "duy tân")])
        self.assertEqual(va.address_keys("Số 144 Đội Cấn, Phường Đội Cấn"), [("144", "đội cấn")])
        self.assertEqual(va.address_keys("Số 15, Xã Đàn, Hà Nội"), [("15", "xã đàn")])
        self.assertEqual(va.address_keys("Số 15, Lý Thường Kiệt, Hà Nội"), [("15", "lý thường kiệt")])
        self.assertNotEqual(
            va.address_keys("25B Duy Tân, Hà Nội"),
            va.address_keys("25 Duy Tân, Hà Nội"),
        )

    def test_address_keys_floors_rooms_and_inline_units(self) -> None:
        cases = [
            "Tầng 3, Phòng 301, Số 25A Phố Duy Tân, Cầu Giấy, Hà Nội",
            "P.302, Số 25A Duy Tân, Dịch Vọng Hậu, Cầu Giấy, Hà Nội",
            "Tầng 2 số 25A Duy Tân, Hà Nội",
            "Tầng 2 - Số 25A Duy Tân, Hà Nội",
            "25A Duy Tân (Tầng 2), Hà Nội",
            "Tầng 1-2, 25A Phố Duy Tân, Hà Nội",
        ]
        for addr in cases:
            with self.subTest(addr=addr):
                self.assertEqual(va.address_keys(addr), [("25a", "duy tân")])
        self.assertEqual(
            va.address_keys("Số 15 Phố Đội Cấn, P. Đội Cấn, Q. Ba Đình, Hà Nội"),
            [("15", "đội cấn")],
        )

    def test_address_keys_building_names(self) -> None:
        self.assertEqual(
            va.address_keys("Tòa nhà TTC, Số 19 Phố Duy Tân, Hà Nội"),
            [("19", "duy tân")],
        )
        self.assertEqual(
            va.address_keys("Toà nhà CMC, 11 Duy Tân, Cầu Giấy, Hà Nội"),
            [("11", "duy tân")],
        )
        self.assertEqual(
            va.address_keys("Lotte Center, 54 Liễu Giai, Ba Đình, Hà Nội"),
            [("54", "liễu giai")],
        )
        self.assertEqual(
            va.address_keys("Indochina Plaza, 241 Xuân Thủy, Cầu Giấy, Hà Nội"),
            [("241", "xuân thủy")],
        )
        self.assertEqual(
            va.address_keys("117 Trần Duy Hưng, Charmvit Tower, Hà Nội"),
            [("117", "trần duy hưng")],
        )
        self.assertEqual(
            va.address_keys("Số 25A, Tòa nhà TTC, Phố Duy Tân, Cầu Giấy, Hà Nội"),
            [("25a", "duy tân")],
        )

    def test_address_keys_comma_variations(self) -> None:
        for addr in [
            "Số 39A, Phố Ngô Quyền, Hà Nội",
            "39A, Ngô Quyền, Hoàn Kiếm, Hà Nội",
            "Phòng 8, số 39A, đường Ngô Quyền, Quận Hoàn Kiếm, Hà Nội",
            "Tầng 3, Tòa nhà A, 39A Ngô Quyền, Phường Phan Chu Trinh, Hà Nội",
        ]:
            with self.subTest(addr=addr):
                self.assertEqual(va.address_keys(addr), [("39a", "ngô quyền")])

    def test_address_keys_missing_spaces(self) -> None:
        cases = [
            ("Số25A Đường Duy Tân, Hà Nội", [("25a", "duy tân")]),
            ("Số nhà15 Xã Đàn, Hà Nội", [("15", "xã đàn")]),
            ("25Duy Tân, Hà Nội", [("25", "duy tân")]),
            ("25ADuy Tân, Hà Nội", [("25a", "duy tân")]),
            ("144Đội Cấn, P.Đội Cấn, TP.Hà Nội", [("144", "đội cấn")]),
            ("12/45Liễu Giai, Ba Đình, Hà Nội", [("12/45", "liễu giai")]),
            ("Tầng3, Phòng201, Số15 Đ.Lý Thường Kiệt, Hà Nội", [("15", "lý thường kiệt")]),
            ("Số12 ngõ9 phố Liễu Giai, P.Cống Vị, Q.Ba Đình, Hà Nội", [("12", "ngõ 9 liễu giai")]),
            (
                "Số12 ngách5 ngõ9 phố Liễu Giai, Hà Nội",
                [("12", "ngách 5 ngõ 9 liễu giai"), ("12", "ngách 9/5 liễu giai")],
            ),
        ]
        for addr, expected in cases:
            with self.subTest(addr=addr):
                self.assertEqual(va.address_keys(addr), expected)

    def test_address_keys_ngo_variations_and_non_conflation(self) -> None:
        for addr in [
            "Số 12 ngõ 9 phố Liễu Giai, Ba Đình, Hà Nội",
            "12, ngõ 9, phố Liễu Giai, Hà Nội",
            "12 ngõ 9 Liễu Giai, Hà Nội",
            "Tầng 2, số 12, ngõ 9 phố Liễu Giai, Ba Đình, Hà Nội",
        ]:
            with self.subTest(addr=addr):
                self.assertEqual(va.address_keys(addr), [("12", "ngõ 9 liễu giai")])
        self.assertNotEqual(
            va.address_keys("12 ngõ 9 phố Liễu Giai, Hà Nội"),
            va.address_keys("12 phố Liễu Giai, Hà Nội"),
        )

    def test_address_keys_ngach_and_hem(self) -> None:
        self.assertEqual(
            va.address_keys("Số 12, ngách 5, ngõ 9 phố Liễu Giai, Hà Nội"),
            [("12", "ngách 5 ngõ 9 liễu giai"), ("12", "ngách 9/5 liễu giai")],
        )
        self.assertEqual(
            va.address_keys("Số 12, ngách 9/5, ngõ 9 phố Liễu Giai, Hà Nội"),
            [("12", "ngách 9/5 liễu giai"), ("12", "ngách 5 ngõ 9 liễu giai")],
        )
        self.assertEqual(
            va.address_keys("Số 12 ngách 9/5 phố Liễu Giai, Hà Nội"),
            [("12", "ngách 9/5 liễu giai")],
        )
        self.assertEqual(
            va.address_keys("Số 12 hẻm 2 ngách 5 ngõ 9 phố Liễu Giai, Hà Nội"),
            [("12", "hẻm 2 ngách 5 ngõ 9 liễu giai")],
        )
        self.assertEqual(va.address_keys("Số 12 ngách 5 phố Liễu Giai, Hà Nội"), [])

    def test_address_keys_compound_slash_numbers_not_simplified(self) -> None:
        self.assertEqual(va.address_keys("Số 12/45 Phố Duy Tân, Hà Nội"), [("12/45", "duy tân")])
        self.assertEqual(va.address_keys("35/39A Ngô Quyền, Hà Nội"), [("35/39a", "ngô quyền")])
        self.assertEqual(
            va.address_keys("12 / 45 / 6B, Ngõ 9, Phố Liễu Giai, Hà Nội"),
            [("12/45/6b", "ngõ 9 liễu giai")],
        )
        self.assertNotIn(("12", "duy tân"), va.address_keys("Số 12/45 Phố Duy Tân, Hà Nội"))
        self.assertNotIn(("45", "duy tân"), va.address_keys("Số 12/45 Phố Duy Tân, Hà Nội"))

    def test_never_uses_alley_floor_or_room_as_house_number(self) -> None:
        for addr in [
            "Ngõ 9 phố Liễu Giai, Hà Nội",
            "Tầng 3, Đường Duy Tân, Hà Nội",
            "Tầng 2, ngõ 9 phố Liễu Giai, Hà Nội",
            "Phòng 205, Phố Xã Đàn, Hà Nội",
            "Tầng 1, Căn 25, Hà Nội",
            "Số phòng 301, Đường Cầu Giấy, Hà Nội",
        ]:
            with self.subTest(addr=addr):
                self.assertEqual(va.address_keys(addr), [])

    def test_never_conflates_multiple_or_range_addresses(self) -> None:
        for addr in [
            "Số 35-37 Duy Tân, Hà Nội",
            "Số 35, 37 Duy Tân, Hà Nội",
            "Số 35 & 37 Duy Tân, Hà Nội",
            "Số 35 + 37 Duy Tân, Hà Nội",
            "Số 35 và 37 Duy Tân, Hà Nội",
            "Số 35 Ngô Quyền, 39A Ngô Quyền, Hà Nội",
            "10 Duy Tân; 12 Duy Tân, Hà Nội",
            "Số 35 Ngô Quyền, Phố Lý Thường Kiệt, Hà Nội",
        ]:
            with self.subTest(addr=addr):
                self.assertEqual(va.address_keys(addr), [])

    def test_rejects_ambiguous_alley_rural_ward_only_and_relative(self) -> None:
        for addr in [
            "Số 25 ngõ 8, Hà Nội",
            "Ngõ 18, 39A Ngô Quyền, Hà Nội",
            "Tầng 8, ngõ 25, 39A Ngô Quyền",
            "Số 3, ngách 5, 39A Ngô Quyền",
            "Số 3, Phường Tân Mai, Hà Nội",
            "Thôn 2, 39A Ngô Quyền, Hà Nội",
            "Đối diện số 25 Duy Tân, Hà Nội",
            "Ngã tư Xuân Thủy - Cầu Giấy, Hà Nội",
        ]:
            with self.subTest(addr=addr):
                self.assertEqual(va.address_keys(addr), [])

    def test_rejects_empty_zero_oversized_and_decimal_numbers(self) -> None:
        for addr in [
            "",
            "   ",
            "Hà Nội, Việt Nam",
            "0 Duy Tân, Hà Nội",
            "0/12 Duy Tân, Hà Nội",
            "12/0 Duy Tân, Hà Nội",
            "0101234567 Duy Tân, Hà Nội",
            "12.5 Duy Tân, Hà Nội",
        ]:
            with self.subTest(addr=addr):
                self.assertEqual(va.address_keys(addr), [])

    def test_osm_matching_symmetry(self) -> None:
        osm_pair = ("12", va.street_key(unicodedata.normalize("NFD", "Ngách 9/5 Phố Liễu Giai")))
        biz_keys = va.address_keys("Số 12, ngách 5, ngõ 9, Phố Liễu Giai, Ba Đình, Hà Nội")
        self.assertIn(osm_pair, biz_keys)

        tone_osm = ("25a", va.street_key("Phố Yên Hoà"))
        self.assertIn(tone_osm, va.address_keys("Tầng 2, 25A Yên Hòa, Cầu Giấy, Hà Nội"))


if __name__ == "__main__":
    unittest.main()
