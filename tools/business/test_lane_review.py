import unittest

from alley_points import canonical
from coverage_queue import pending, profile
from lane_address import compressed, lane_key
from lane_graph import chain


class LaneReview(unittest.TestCase):
    def test_components(self):
        expected = ("12a", "ngách 100/25 đội cấn")
        for raw in (
            "Nhà số 12A ngách 25, ngõ 100 phố Đội Cấn, tổ 2",
            "12a, ngõ 100, ngách 25 Đội Cấn",
            "Số 12A ngách 100/25 ngõ 100 Đội Cấn",
            "Số 12A ngõ 100/25, Đội Cấn",
        ):
            self.assertEqual(lane_key(raw), expected)
        self.assertEqual(canonical("Ngõ 100/25 Đội Cấn"), expected[1])
        self.assertEqual(
            chain("hẻm 100/25/7 đội cấn"),
            ["đội cấn", "ngõ 100 đội cấn", expected[1], "hẻm 100/25/7 đội cấn"],
        )
        self.assertEqual(lane_key("Số 05 ngõ 09 Duy Tân"), ("5", "ngõ 9 duy tân"))

    def test_ambiguous(self):
        for raw in (
            "Số 12 ngách 100/25 ngõ 99 Đội Cấn",
            "Số 12-14 ngõ 100 Đội Cấn",
            "Tầng 8 ngõ 100 Đội Cấn",
            "12 ngõ 100 Đội Cấn, 14 Kim Mã",
            "Số 12 ngách 10025 Đội Cấn",
            "Phòng 12, ngõ 100 Đội Cấn",
            "Số 12/1 ngõ 100 Đội Cấn",
            "Ngõ 100 Đội Cấn",
        ):
            self.assertIsNone(lane_key(raw))
        self.assertEqual(
            compressed("12 ngách 10025 Đội Cấn"), ("ngách", "10025", "đội cấn")
        )

    def test_no_overwrites(self):
        directory = {
            i: {
                "dia_chi": "Số 6 ngõ 36 Nguyên Hồng, Phường Láng Hạ, Quận Đống Đa",
                "trang_thai_vi_tri": "chua_co_diem",
            }
            for i in range(6)
        }
        directory[1]["trang_thai_vi_tri"] = "da_duyet_dia_chi"
        directory[2]["dia_chi"] = ""
        directory[3]["trang_thai_vi_tri"] = "cung_ma_dia_chi_da_duyet"
        base = {i: {"location": None} for i in directory}
        base[4] = {"location": {"tier": "I"}}
        result = list(pending(directory, base, {5: {}}))
        self.assertEqual(profile(result)["records"], 1)
        self.assertTrue(result[0]["urban_lane"])
