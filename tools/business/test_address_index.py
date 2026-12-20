import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import address_index as idx
import toa_do


class AddressTests(unittest.TestCase):
    def test_exact_street_and_house(self):
        self.assertEqual(idx.address_key("Số nhà 25A đường Duy Tân, Hà Nội"), ("25a", "duy tân"))
        self.assertEqual(idx.address_key("Số 144 Đội Cấn, Phường Đội Cấn"), ("144", "đội cấn"))
        self.assertEqual(idx.address_key("Số 15, Xã Đàn, Hà Nội"), ("15", "xã đàn"))
        self.assertEqual(idx.address_key("Số 15, Lý Thường Kiệt, Hà Nội"), ("15", "lý thường kiệt"))
        self.assertIsNone(idx.address_key("Số 25 ngõ 8, Hà Nội"))
        self.assertIsNone(idx.address_key("Tầng 1, Căn 25, Hà Nội"))
        self.assertNotEqual(idx.address_key("25B Duy Tân, Hà Nội"), idx.address_key("25 Duy Tân, Hà Nội"))

    def test_offices_and_comma_separated_house_numbers(self):
        for address in [
            "Số 39A, Phố Ngô Quyền, Hà Nội",
            "Tầng 3, Tòa nhà A, 39A Ngô Quyền, Phường X",
            "Phòng 8, số 39A, đường Ngô Quyền, Quận X",
        ]:
            self.assertEqual(idx.address_key(address), ("39a", "ngô quyền"))
        for address in [
            "Ngõ 18, 39A Ngô Quyền, Hà Nội",
            "Số 3, ngách 5, 39A Ngô Quyền",
            "Tầng 8, ngõ 25, 39A Ngô Quyền",
            "Số 35 Ngô Quyền, 39A Ngô Quyền",
            "Tầng 1, 35/39A Ngô Quyền",
            "Số 3, Phường Tân Mai, Hà Nội",
            "Thôn 2, 39A Ngô Quyền",
        ]:
            self.assertIsNone(idx.address_key(address), address)

    def test_duplicate_osm_keys_and_missing_ward(self):
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / "example.csv"
            src.write_text('site_id,ten,dia_chi\nA,Test,"25 Duy Tân, Hà Nội"\n', encoding="utf8")
            layer = Path(temp) / "data.jsonl.gz"
            with gzip.open(layer, "wt", encoding="utf8") as f:
                for i in [1, 2]:
                    f.write(json.dumps([f"node/{i}", "25", "Phố Duy Tân", 105.8, 21.05]) + "\n")
            index = idx.load_index(layer)
            with patch.object(idx, "locate", return_value="00166") as locate:
                self.assertEqual(idx.matches(src, index, []), [])
                index[("25", "duy tân")].pop()
                rows = idx.matches(src, index, [])
                self.assertEqual(rows[0]["trang_thai"], "can_xac_minh_dia_chi")
                locate.return_value = "TREN_BIEN"
                self.assertEqual(idx.matches(src, index, []), [])

    def test_overrides_are_bound_to_address(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            src = folder / "example.csv"
            chosen = folder / "selected.csv"
            with src.open("w", encoding="utf8", newline="") as stream:
                csv.writer(stream).writerows(
                    [["site_id", "ten", "dia_chi"], ["A", "Test", "25 Duy Tân, Hà Nội"]]
                )
            chosen.write_text(
                'site_id,dia_chi,query,ma_xa_gis\nA,"25 Duy Tân, Hà Nội","25 Phố Duy Tân, Hà Nội",00166\n',
                encoding="utf8",
            )
            sites, queries = toa_do.data(src, selected=chosen)
            self.assertEqual(sites[0][0]["ma_xa_du_kien"], "00166")
            self.assertIn("Phố", next(iter(queries.values())))
            src.write_text('site_id,ten,dia_chi\nA,Test,"26 Duy Tân, Hà Nội"\n', encoding="utf8")
            _, queries = toa_do.data(src, selected=chosen)
            self.assertTrue(next(iter(queries.values())).startswith("26 "))


if __name__ == "__main__":
    unittest.main()
