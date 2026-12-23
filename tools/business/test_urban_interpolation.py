import csv
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import shapely as sh
from location_checks import metric
from urban_export import enrich, export, snapshot
from urban_interpolation import estimate


class InterpolationTests(unittest.TestCase):
    def setUp(self):
        self.region = sh.box(105.8, 21, 105.81, 21.01)
        self.geo = SimpleNamespace(
            roads={"mẫu": []},
            ward=lambda *args: "01",
            wards={"01": self.region},
            nearest=lambda street, xy: (5, 12),
            road_tree=lambda street: sh.STRtree(
                [metric(sh.LineString([(105.80, 21.002), (105.82, 21.002)]))]
            ),
            regions=lambda address: [(33, self.region)],
        )
        self.a = ["node/11", "10", "mẫu", 105.801, 21.002]
        self.b = ["way/13", "14", "mẫu", 105.8014, 21.002]
        self.numbers = {("10", "mẫu"): [self.a]}
        self.junctions = {("14", "mẫu"): self.b}

    def find(self, n="12"):
        return estimate(self.geo, self.numbers, self.junctions, (n, "mẫu"), self.region)

    def test_bracket(self):
        r = self.find()
        self.assertEqual((r["tier"], r["osm_ids"]), ("E", ["node/11", "way/13"]))
        self.assertIn("moc_ngo", r["reason"])
        self.assertAlmostEqual(sh.from_wkt(r["wkt"]).x, 105.8012)
        for n in ("12a", "11", "8", "16", "10", "14"):
            self.assertIsNone(self.find(n))
        self.numbers["12a", "mẫu"] = [self.a]
        self.assertIsNone(self.find())

    def test_distant_conflicting_and_reversed(self):
        self.numbers["10", "mẫu"].append(["node/17", "10", "mẫu", 105.805, 21.002])
        self.assertIsNone(self.find())
        self.numbers["10", "mẫu"].pop()
        self.numbers["8", "mẫu"] = [["node/12", "8", "mẫu", 105.8016, 21.002]]
        self.assertIsNone(self.find())
        self.numbers.pop(("8", "mẫu"))
        self.b[3] = 105.808
        self.assertIsNone(self.find())

    def test_reject_chord_across_a_corner(self):
        self.b[-2:] = (105.8012, 21.0022)
        street = sh.LineString([self.a[-2:], (105.801, 21.0022), self.b[-2:]])
        self.geo.road_tree = lambda name: sh.STRtree([metric(street)])
        self.assertIsNone(self.find())

    def test_ward_and_bend(self):
        self.geo.nearest = lambda k, xy: (48 if 105.80105 < xy[0] < 105.80113 else 8, 1)
        self.assertIsNone(self.find())
        self.geo.nearest = lambda k, xy: (8, 1)
        self.geo.ward = lambda x, y: "01" if x < 105.80135 else "02"
        self.assertIsNone(self.find())
        self.geo.ward = lambda x, y: "01"
        self.region = self.region.difference(sh.box(105.80108, 21, 105.80115, 21.01))
        self.assertIsNone(self.find())

    def test_opt_in_and_idempotence(self):
        row = {
            "site_id": "x",
            "trang_thai_vi_tri": "chua_co_diem",
            "dia_chi": "Số 12 phố Mẫu, Phường Cũ, Quận Mẫu, Hà Nội",
        }
        base = {"x": {"location": {"tier": "R", "label": "mẫu", "ward_code": "01"}}}
        extra = {}
        matcher = SimpleNamespace(geo=self.geo, junctions=self.junctions, landmarks={})

        def run():
            return enrich({"x": row}, base, extra, matcher, self.numbers, {"01"})

        for state in ("da_duyet_dia_chi", "cung_ma_dia_chi_da_duyet", "cho_duyet_osm"):
            row["trang_thai_vi_tri"] = state
            self.assertFalse(run())
        row["trang_thai_vi_tri"] = "chua_co_diem"
        self.assertEqual(run()["pending"], 1)
        self.assertEqual(base["x"]["location"]["tier"], "R")
        self.assertEqual(extra["x"]["location"]["tier"], "E")
        self.assertFalse(run())


class SnapshotTests(unittest.TestCase):
    def test_refuse_stale_or_incomplete_snapshots(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            row = {"ten": "Example", "site_id": "x", "ma_so": "", "dia_chi": "12 Mẫu"}
            with (folder / "danh_ba_tong_hop.csv").open(
                "w", encoding="utf8", newline=""
            ) as stream:
                writer = csv.DictWriter(stream, fieldnames=list(row))
                writer.writeheader()
                writer.writerow(row)

            def save(name, values):
                with gzip.open(
                    folder / (name + ".jsonl.gz"), "wt", encoding="utf8"
                ) as f:
                    for v in values:
                        f.write(json.dumps(v) + "\n")

            item = dict(row, location=None)
            save("company_extension", [])
            for invalid in [[], [item, item], [dict(item, ten="other")]]:
                save("company_map", invalid)
                with self.assertRaises(ValueError):
                    snapshot(folder)
            save("company_map", [dict(item, location={"tier": "C"})])
            save("company_extension", [dict(item, location={"tier": "E"})])
            with self.assertRaises(ValueError):
                snapshot(folder)
            with self.assertRaises(ValueError):
                export(folder, folder, folder)
