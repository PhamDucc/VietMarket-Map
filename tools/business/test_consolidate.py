import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import consolidate as c


class SummaryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.base = self.folder / "danh_ba.csv"
        self.header = "site_id,ten,dia_chi,ma_so\n"
        self.base.write_text(
            self.header + "A,Cafe,X,0000000001\nB,Cafe,X,0000000001\nC,Cafe,X,0000000002\nD,Shop,X,\n",
            encoding="utf8",
        )
        self.other = self.folder / "annex.csv"
        self.other.write_text(self.header + "E,Branch,,0000000001001\n", encoding="utf8")
        self.props = dict(
            site_id="A",
            ten="Cafe",
            dia_chi="X",
            ma_so="0000000001",
            ma_xa_gis="00292",
            bang_chung="Source",
            nguon_toa_do="Provider",
        )
        self.review = self.folder / "review.geojson"
        self.review.write_text(
            json.dumps(
                dict(
                    features=[
                        dict(properties=self.props, geometry=dict(type="Point", coordinates=[105.84, 21.00]))
                    ]
                )
            ),
            encoding="utf8",
        )

    def test_separate_companies_and_suppress_duplicate_pins(self):
        addresses = [
            dict(
                site_id=k,
                osm_id="node/1",
                query="X",
                lon=105.84,
                lat=21,
                ma_xa_gis="00292",
                nguon="OSM",
                ghi_cong="test",
            )
            for k in "ABCD"
        ]
        with patch.object(c.gis, "locate", return_value="00292"):
            summary = c.write_bundle(self.folder, self.other, self.review, [], addresses, {"C"})
        self.assertEqual(summary["distinct_parent_codes"], 2)
        self.assertEqual(summary["distinct_registration_codes"], 3)
        self.assertEqual(sum(summary["address_status"].values()), 5)
        self.assertEqual(summary["possible_duplicate_name_address_groups"], 1)
        self.assertEqual(summary["pending_osm_features"], 1)
        self.assertEqual(summary["pending_osm_parent_codes"], 1)
        self.assertEqual(summary["pending_osm_wards"], 1)
        self.assertEqual(summary["pending_osm_sites"], 2)
        with (self.folder / "doanh_nghiep_cho_duyet.csv").open(encoding="utf-8-sig", newline="") as stream:
            pending = list(csv.DictReader(stream))
        self.assertEqual([r["site_id"] for r in pending], ["C", "D"])
        self.assertEqual(pending[0]["ma_so"], "0000000002")
        self.assertEqual(pending[0]["ma_xa_osm"], "00292")
        self.assertNotIn("lon", pending[0])
        with (self.folder / "danh_ba_tong_hop.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([r["site_id"] for r in rows if r["lon"]], ["A"])
        self.assertEqual(rows[1]["trang_thai_vi_tri"], "cung_ma_dia_chi_da_duyet")
        self.assertEqual(rows[2]["trang_thai_vi_tri"], "cho_duyet_wemap")
        self.assertEqual(rows[3]["trang_thai_vi_tri"], "cho_duyet_osm")
        self.assertEqual(rows[4]["trang_thai_vi_tri"], "thieu_dia_chi")
        features = json.loads((self.folder / "dia_chi_cho_duyet.geojson").read_text("utf8"))["features"]
        self.assertEqual(features[0]["properties"]["site_ids"], ["C", "D"])
        self.assertEqual(features[0]["properties"]["review"], "pending")

    def test_reject_stale_approvals(self):
        rows = c.directory([self.base])
        with self.assertRaises(ValueError):
            c.points(rows, self.review, [])
        rows["A"]["ma_so"] = "0000000009"
        with patch.object(c.gis, "locate", return_value="00292"), self.assertRaises(ValueError):
            c.points(rows, self.review, [])
        with self.assertRaises(ValueError):
            c.directory([self.base, self.base])

    def test_invalid_registration_stays_in_source_but_is_never_inferred(self):
        self.base.write_text(
            self.header + "A,Cafe,X,123456789\nB,Shop,Y,0000000002-007\nC,Unit,Z,000-000-0001\n",
            encoding="utf8",
        )
        data = c.directory([self.base])
        self.assertEqual(data["A"]["ma_so"], "")
        self.assertIn("kiem_tra_ma_so", data["A"]["ghi_chu"])
        self.assertEqual(data["B"]["ma_so"], "0000000002007")
        self.assertEqual(data["C"]["ma_so"], "")
        self.assertIn("123456789", self.base.read_text("utf8"))

    def test_no_review_or_coordinates_by_default(self):
        s = c.write_bundle(self.folder, None, None, None, [], set())
        self.assertEqual(s["address_status"], {"chua_co_diem": 4})
        self.assertEqual(s["pending_osm_features"], 0)
