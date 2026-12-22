import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path

import shapely as sh
from company_extension import Extension, eligible, export
from company_map import anchors


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.raw = raw = Path(folder.name)
        self.area = sh.box(105.78, 21, 105.82, 21.05)
        feature = {
            "geometry": json.loads(sh.to_geojson(self.area)),
            "properties": {"ma_xa": "00001", "ten": "Phường Mới"},
        }
        (raw / "hn_126_danso_2025.geojson").write_text(
            json.dumps({"features": [feature]}), "utf8"
        )
        (raw / "hanoi_historic_wards.json").write_text(
            json.dumps([["phuong cu", 99, self.area.wkt]]), "utf8"
        )
        self.save(
            "hanoi_roads",
            [
                [1, "Phố Mẫu", "residential", "LINESTRING (105.77 21.02,105.84 21.02)"],
                [2, "Phố Thái Hà", "residential", "LINESTRING (105.8 21,105.8 21.05)"],
            ],
        )
        self.save(
            "hanoi_addresses",
            [
                ["node/7", "12", "Phố Mẫu", 105.80, 21.0201],
                ["node/8", "48", "Phố Mẫu", 105.802, 21.0201],
                ["way/33", "14-16", "Phố Mẫu", 105.8001, 21.0201],
            ],
        )
        self.save(
            "hanoi_landmarks",
            [
                [
                    "way/136257265",
                    "building",
                    "commercial",
                    ["Việt Tower"],
                    "1",
                    "Phố Thái Hà",
                    105.8,
                    21.0201,
                ]
            ],
        )
        self.idx = Extension(raw)
        self.suffix = ", Phường Cũ, Quận Mẫu, Thành phố Hà Nội"

    def save(self, name, items):
        with gzip.open(self.raw / (name + ".jsonl.gz"), "wt", encoding="utf8") as fh:
            for row in items:
                print(json.dumps(row), file=fh)

    def test_extended_only_and_no_extrapolation(self):
        self.assertIsNone(
            anchors(self.idx.numbers, ("24", "mẫu"), self.area, self.idx.geo)
        )
        match = self.idx.match("Số 24 Phố Mẫu" + self.suffix)
        self.assertEqual(
            (match["tier"], match["method"], match["street_id"]),
            ("E", "extended_interpolation", 1),
        )
        self.assertEqual(set(match["osm_ids"]), {"node/7", "node/8"})
        self.assertAlmostEqual(sh.from_wkt(match["wkt"]).x, 105.8006667, 7)
        for n in ["10", "12", "23", "52", "24A", "24/3"]:
            self.assertIsNone(self.idx.match(f"Số {n} Phố Mẫu" + self.suffix))
        self.idx.numbers[("48", "mẫu")][0][-2] = 105.81
        self.assertIsNone(self.idx.match("Số 24 Phố Mẫu" + self.suffix))

    def test_range_and_conflicting_input(self):
        match = self.idx.match("Số 14 – 16, Phố Mẫu" + self.suffix)
        self.assertEqual(match["method"], "address_range")
        for invalid in [
            "Tầng 14-16 Phố Mẫu",
            "Số 14-18 Phố Mẫu",
            "Số 14-16 ngõ 6 Phố Mẫu",
            "Đối diện số 14-16 Phố Mẫu",
            "Số 14-16 Phố Khác",
        ]:
            self.assertIsNone(self.idx.match(invalid + self.suffix))
        self.assertIsNone(self.idx.match("Số 14-16 Phố Mẫu, Phường Khác, Quận Mẫu"))
        self.idx.ranges[("14", "16", "mẫu")].append(
            ["node/46", "14-16", "Mẫu", 105.8, 21.02]
        )
        self.assertIsNone(self.idx.match("Số 14-16 Phố Mẫu" + self.suffix))

    def test_alias_requires_object_and_address(self):
        address = "Tầng 8 tòa nhà VietTower, số 1 phố Thái Hà" + self.suffix
        hit = self.idx.match(address)
        self.assertEqual((hit["method"], hit["historic_id"]), ("building_alias", 99))
        for changed in [
            address.replace("số 1", "số 10"),
            address.replace("Thái Hà", "Khác"),
            address.replace("Cũ", "Khác"),
            address.replace("VietTower", "Việt Nam"),
        ]:
            self.assertIsNone(self.idx.match(changed))
        self.idx.buildings["way/136257265"][3] = ["Tòa khác"]
        self.assertIsNone(self.idx.match(address))

    def test_numbered_building_rejects_suffix_and_changed_name(self):
        self.idx.geo.roads["nguyễn phong sắc"] = self.idx.geo.roads["mẫu"]
        building = [
            "way/1117824227",
            "building",
            "yes",
            ["AZ Lâm Viên Complex"],
            "107",
            "Đường Nguyễn Phong Sắc",
            105.8001,
            21.0201,
        ]
        self.idx.buildings[building[0]] = building
        addr = "Tòa AZ Lâm Viên, số 107 đường Nguyễn Phong Sắc" + self.suffix
        self.assertEqual(self.idx.match(addr)["method"], "building_alias")
        for bad in [
            "107A",
            "7",
            "2107",
            "8/107",
            "101-107",
            "101 – 107",
            "101 - 107",
            "101–107",
            "8 / 107",
            "8 + 107",
            "tầng 107",
            "phòng số 107",
        ]:
            self.assertIsNone(self.idx.match(addr.replace("107", bad)))
        building[4] = "107A"
        self.assertIsNone(self.idx.match(addr))

    def test_only_pending_references_and_atomic_export(self):
        items = []
        with (self.raw / "danh_ba_tong_hop.csv").open(
            "w", encoding="utf8", newline=""
        ) as f:
            fields = ["site_id", "ten", "dia_chi", "ma_so", "trang_thai_vi_tri"]
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for site in ["R", "N", "Z", "none", "A", "B", "C", "I", "V"]:
                item = {
                    "site_id": site,
                    "ten": "Mẫu",
                    "dia_chi": "Số 24 phố Mẫu" + self.suffix,
                    "ma_so": "",
                }
                w.writerow(
                    dict(
                        **item,
                        trang_thai_vi_tri="da_duyet_dia_chi"
                        if site == "V"
                        else "chua_co_diem",
                    )
                )
                items.append(
                    dict(
                        **item,
                        location=None if site in ("none", "V") else {"tier": site},
                    )
                )
        self.save("company_map", items)
        self.assertEqual(
            [r["site_id"] for r in eligible(self.raw)], ["R", "N", "Z", "none"]
        )
        out = self.raw / "extension.jsonl.gz"
        self.assertEqual(export(self.raw, self.raw, out), {"extended_interpolation": 4})
        before = out.read_bytes()
        items[-1]["ten"] = "Khác"
        self.save("company_map", items)
        with self.assertRaises(ValueError):
            export(self.raw, self.raw, out)
        self.assertEqual(before, out.read_bytes())
        for source in [
            "company_map.jsonl.gz",
            "hanoi_addresses.jsonl.gz",
            "hanoi_landmarks.jsonl.gz",
        ]:
            with self.assertRaisesRegex(ValueError, "separate"):
                export(self.raw, self.raw, self.raw / source)
