"""Unit test cho tools/business/review_queue.py (dữ liệu tổng hợp SYN-*, chạy ngoại tuyến)."""

import csv
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import review_queue as rq

INPUT_FIELDS = (
    "site_id",
    "ten",
    "ma_so",
    "loai_hinh",
    "tinh_trang",
    "dia_chi",
    "nguon",
    "ma_xa_du_kien",
    "query",
    "so_ho_so_cung_dia_chi",
    "ngay_tra",
    "phan_loai",
    "ung_vien",
    "lon",
    "lat",
    "ma_xa_gis",
    "kiem_tra_ranh",
    "so_nha",
    "duong",
    "loai_diem",
    "nhan",
    "ghi_cong",
    "nghi_trung_ten_dia_chi",
)


def make_row(**overrides: str) -> dict[str, str]:
    base = {k: "" for k in INPUT_FIELDS}
    base.update(
        site_id="SYN-001",
        ten="Quán mẫu A",
        ma_so="",
        loai_hinh="cafe",
        tinh_trang="Đang hoạt động",
        dia_chi="Số 25 Phố Duy Tân, Phường Dịch Vọng Hậu, Quận Cầu Giấy, Hà Nội",
        nguon="tong_hop",
        ma_xa_du_kien="00166",
        query="Số 25 Phố Duy Tân, Phường Dịch Vọng Hậu, Quận Cầu Giấy, Hà Nội, Việt Nam",
        so_ho_so_cung_dia_chi="1",
        ngay_tra="2026-12-19T00:00:00+00:00",
        phan_loai="can_duyet",
        ung_vien="W-cand0000000001",
        lon="105.7832",
        lat="21.0315",
        ma_xa_gis="00166",
        kiem_tra_ranh="trong_ha_noi",
        so_nha="25",
        duong="Phố Duy Tân",
        loai_diem="cafe",
        nhan="25 Phố Duy Tân, Dịch Vọng Hậu, Cầu Giấy, Hà Nội, Việt Nam",
        ghi_cong="ODbL",
        nghi_trung_ten_dia_chi="",
    )
    base.update(overrides)
    return base


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: tuple[str, ...] = INPUT_FIELDS) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


class TestReviewQueue(unittest.TestCase):
    def test_exact_match_single_candidate_is_priority_and_never_auto_approved(self) -> None:
        queue = rq.build_review_queue([make_row()])
        self.assertEqual(len(queue), 1)
        row = queue[0]
        self.assertEqual(row["site_id"], "SYN-001")
        self.assertEqual(row["trang_thai_duyet"], "chua_duyet")
        self.assertEqual(row["goi_y"], "uu_tien_duyet")
        self.assertEqual(row["ly_do"], "khop_so_nha_duong_trong_ranh")
        self.assertEqual(row["co_trung"], "")
        self.assertEqual(row["so_ung_vien"], "1")
        self.assertEqual(row["ung_vien_tot_nhat"], "W-cand0000000001")
        self.assertEqual(row["diem_ung_vien_tot_nhat"], "100")
        self.assertEqual(row["ung_vien_thu_hai"], "")
        self.assertEqual(row["chenh_lech_ung_vien"], "")
        self.assertEqual(row["so_nha_tra"], "25")
        self.assertEqual(row["so_nha_phan_hoi"], "25")
        self.assertEqual(row["duong_tra"], "duy tan")

    def test_multi_candidate_clear_gap_vs_ambiguous_gap(self) -> None:
        clear_rows = [
            make_row(
                site_id="SYN-CLEAR",
                ung_vien="W-good",
                so_nha="25",
                duong="Phố Duy Tân",
            ),
            make_row(
                site_id="SYN-CLEAR",
                ung_vien="W-bad",
                so_nha="99",
                duong="Phố Xuân Thủy",
                nhan="99 Phố Xuân Thủy, Cầu Giấy, Hà Nội",
            ),
        ]
        narrow_rows = [
            make_row(
                site_id="SYN-NARROW",
                ung_vien="W-n1",
                so_nha="25",
                duong="Phố Duy Tân",
            ),
            make_row(
                site_id="SYN-NARROW",
                ung_vien="W-n2",
                so_nha="25A",
                duong="Phố Duy Tân",
                nhan="25A Phố Duy Tân, Dịch Vọng Hậu, Cầu Giấy, Hà Nội",
            ),
        ]
        # Evaluate the two independent hypothetical matches separately.
        queue = {r["site_id"]: r for case in (clear_rows, narrow_rows) for r in rq.build_review_queue(case)}

        clear = queue["SYN-CLEAR"]
        self.assertEqual(clear["goi_y"], "uu_tien_duyet")
        self.assertEqual(clear["so_ung_vien"], "2")
        self.assertEqual(clear["ung_vien_tot_nhat"], "W-good")
        self.assertEqual(clear["ung_vien_thu_hai"], "W-bad")
        self.assertGreaterEqual(int(clear["chenh_lech_ung_vien"]), rq.AMBIGUOUS_GAP)

        narrow = queue["SYN-NARROW"]
        self.assertEqual(narrow["goi_y"], "kiem_tra_thu_cong")
        self.assertEqual(narrow["ung_vien_tot_nhat"], "W-n1")
        self.assertEqual(narrow["ung_vien_thu_hai"], "W-n2")
        self.assertEqual(narrow["chenh_lech_ung_vien"], "12")
        self.assertIn("ung_vien_sat_nhau", narrow["ly_do"].split(";"))

    def test_house_and_street_mismatch_and_floor_prefix_parsing(self) -> None:
        floor_addr = "Tầng 1, Số 25 Phố Duy Tân, Phường Dịch Vọng Hậu, Quận Cầu Giấy, Hà Nội"
        rows = [
            make_row(site_id="SYN-FLOOR", dia_chi=floor_addr, query=floor_addr, ung_vien="W-f1"),
            make_row(
                site_id="SYN-HOUSE",
                ung_vien="W-h1",
                so_nha="27",
                duong="Phố Duy Tân",
                nhan="27 Phố Duy Tân, Dịch Vọng Hậu, Cầu Giấy, Hà Nội",
            ),
            make_row(
                site_id="SYN-NO-HOUSE",
                phan_loai="kiem_tra_thieu_so_nha",
                ung_vien="W-nh1",
                so_nha="",
                duong="Phố Duy Tân",
                nhan="Phố Duy Tân, Dịch Vọng Hậu, Cầu Giấy, Hà Nội",
            ),
            make_row(
                site_id="SYN-STREET",
                ung_vien="W-st1",
                so_nha="25",
                duong="Phố Trần Thái Tông",
                nhan="25 Phố Trần Thái Tông, Dịch Vọng Hậu, Cầu Giấy, Hà Nội",
            ),
        ]
        by_id = {r["site_id"]: r for r in rq.build_review_queue(rows)}

        self.assertEqual(by_id["SYN-FLOOR"]["goi_y"], "uu_tien_duyet")
        self.assertEqual(by_id["SYN-FLOOR"]["so_nha_tra"], "25")
        self.assertEqual(by_id["SYN-FLOOR"]["duong_tra"], "duy tan")

        self.assertEqual(by_id["SYN-HOUSE"]["goi_y"], "kiem_tra_thu_cong")
        self.assertIn("lech_so_nha", by_id["SYN-HOUSE"]["ly_do"].split(";"))

        self.assertEqual(by_id["SYN-NO-HOUSE"]["goi_y"], "kiem_tra_thu_cong")
        self.assertIn("thieu_so_nha_phan_hoi", by_id["SYN-NO-HOUSE"]["ly_do"].split(";"))

        self.assertEqual(by_id["SYN-STREET"]["goi_y"], "kiem_tra_thu_cong")
        self.assertIn("lech_duong", by_id["SYN-STREET"]["ly_do"].split(";"))

    def test_boundary_flags(self) -> None:
        rows = [
            make_row(
                site_id="SYN-OUT-FLAG", ung_vien="W-o1", kiem_tra_ranh="NGOAI_HOAC_HO_RANH", ma_xa_gis=""
            ),
            make_row(
                site_id="SYN-OUT-BBOX",
                ung_vien="W-o2",
                lon="106.70",
                lat="10.77",
                kiem_tra_ranh="trong_ha_noi",
                ma_xa_gis="00166",
            ),
            make_row(site_id="SYN-EDGE", ung_vien="W-e1", kiem_tra_ranh="TREN_BIEN", ma_xa_gis=""),
            make_row(site_id="SYN-OVERLAP", ung_vien="W-ov1", kiem_tra_ranh="CHONG_LAN", ma_xa_gis=""),
            make_row(site_id="SYN-WARD", ung_vien="W-w1", kiem_tra_ranh="lech_ma_xa", ma_xa_gis="00169"),
        ]
        by_id = {r["site_id"]: r for r in rq.build_review_queue(rows)}
        expected = {
            "SYN-OUT-FLAG": "ngoai_bien",
            "SYN-OUT-BBOX": "ngoai_bien",
            "SYN-EDGE": "tren_bien",
            "SYN-OVERLAP": "chong_lan_ranh",
            "SYN-WARD": "lech_ma_xa",
        }
        for sid, flag in expected.items():
            self.assertEqual(by_id[sid]["goi_y"], "kiem_tra_thu_cong")
            self.assertIn(flag, by_id[sid]["ly_do"].split(";"))

    def test_missing_coords_unqueried_excluded_and_not_found(self) -> None:
        rows = [
            make_row(site_id="SYN-BAD-COORD", ung_vien="W-badc", lon="not-a-num", lat="21.03"),
            make_row(
                site_id="SYN-UNQUERIED",
                phan_loai="chua_tra",
                ngay_tra="",
                ung_vien="",
                lon="",
                lat="",
                ma_xa_gis="",
                kiem_tra_ranh="",
                so_nha="",
                duong="",
                nhan="",
            ),
            make_row(
                site_id="SYN-SKIP",
                phan_loai="bo_qua",
                ngay_tra="",
                ung_vien="",
                lon="",
                lat="",
                ma_xa_gis="",
                kiem_tra_ranh="",
                so_nha="",
                duong="",
                nhan="",
            ),
            make_row(
                site_id="SYN-NONE",
                phan_loai="khong_tim_thay",
                ung_vien="",
                lon="",
                lat="",
                ma_xa_gis="",
                kiem_tra_ranh="",
                so_nha="",
                duong="",
                nhan="",
            ),
        ]
        by_id = {r["site_id"]: r for row in rows for r in rq.build_review_queue([row])}

        bad = by_id["SYN-BAD-COORD"]
        self.assertEqual(bad["goi_y"], "kiem_tra_thu_cong")
        self.assertIn("thieu_toa_do", bad["ly_do"].split(";"))
        self.assertEqual(bad["lon"], "")
        self.assertEqual(bad["lat"], "")
        self.assertEqual(bad["diem_ung_vien_tot_nhat"], "")

        unq = by_id["SYN-UNQUERIED"]
        self.assertEqual(unq["goi_y"], "kiem_tra_thu_cong")
        self.assertEqual(unq["ly_do"], "chua_tra")
        self.assertEqual(unq["diem_ung_vien_tot_nhat"], "")

        skip = by_id["SYN-SKIP"]
        self.assertEqual(skip["ly_do"].split(";"), ["chua_tra", "bo_qua"])

        none_hit = by_id["SYN-NONE"]
        self.assertEqual(none_hit["ly_do"], "khong_tim_thay")
        self.assertEqual(none_hit["ung_vien_tot_nhat"], "")

    def test_duplicate_flags_and_duplicate_candidate_rows(self) -> None:
        rows = [
            make_row(
                site_id="SYN-D1",
                ten="Quán Trùng",
                ma_so="MST-SYN-1",
                ung_vien="W-shared",
                so_ho_so_cung_dia_chi="2",
                nghi_trung_ten_dia_chi="co",
            ),
            # Cùng site_id và cùng ung_vien -> đánh dấu trung_dong_ung_vien, không đếm đôi
            make_row(
                site_id="SYN-D1",
                ten="Quán Trùng",
                ma_so="MST-SYN-1",
                ung_vien="W-shared",
                so_ho_so_cung_dia_chi="2",
                nghi_trung_ten_dia_chi="co",
            ),
            make_row(
                site_id="SYN-D2",
                ten="Quán Trùng",
                ma_so="MST-SYN-1",
                ung_vien="W-shared",
                so_ho_so_cung_dia_chi="2",
                nghi_trung_ten_dia_chi="co",
            ),
        ]
        by_id = {r["site_id"]: r for r in rq.build_review_queue(rows)}
        d1 = by_id["SYN-D1"]
        d2 = by_id["SYN-D2"]

        self.assertEqual(d1["goi_y"], "kiem_tra_thu_cong")
        self.assertEqual(d1["so_ung_vien"], "1")
        for flag in (
            "trung_ten_dia_chi",
            "trung_ma_so",
            "cung_dia_chi_tra",
            "trung_ung_vien",
            "trung_dong_ung_vien",
        ):
            self.assertIn(flag, d1["co_trung"].split(";"))
        self.assertIn("trung_ung_vien", d2["co_trung"].split(";"))
        self.assertNotIn("trung_dong_ung_vien", d2["co_trung"].split(";"))

    def test_formula_injection_is_escaped_without_double_prefix(self) -> None:
        self.assertEqual(rq.safe_csv("=cmd|' /C calc'!A0"), "'=cmd|' /C calc'!A0")
        self.assertEqual(rq.safe_csv("  +1+2"), "'  +1+2")
        self.assertEqual(rq.safe_csv("-10"), "'-10")
        self.assertEqual(rq.safe_csv("@SUM(A1:A2)"), "'@SUM(A1:A2)")
        self.assertEqual(rq.safe_csv("\t=1+1"), "'\t=1+1")
        self.assertEqual(rq.safe_csv("'=1+1"), "'=1+1")
        self.assertEqual(rq.safe_csv("an toàn"), "an toàn")
        self.assertEqual(rq.safe_csv(None), "")

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "ung_vien.csv"
            dst = Path(tmp) / "hang_doi_duyet.csv"
            write_csv(
                src,
                [
                    make_row(
                        site_id="SYN-INJ",
                        ten="=1+1",
                        dia_chi="+25 Phố Duy Tân, Cầu Giấy, Hà Nội",
                        query="25 Phố Duy Tân, Cầu Giấy, Hà Nội",
                        nhan="@bad\nline",
                        ghi_cong="'=already",
                    )
                ],
            )
            rq.write_review_queue(src, dst)
            with dst.open("r", encoding="utf-8-sig", newline="") as f:
                out_row = next(csv.DictReader(f))
            self.assertTrue(out_row["ten"].startswith("'="))
            self.assertTrue(out_row["dia_chi_goc"].startswith("'+"))
            self.assertTrue(out_row["dia_chi_phan_hoi"].startswith("'@"))
            self.assertNotIn("\n", out_row["dia_chi_phan_hoi"])
            self.assertEqual(out_row["ghi_cong"], "'=already")

    def test_cli_round_trip_no_overwrite_and_error_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "ung_vien.csv"
            dst = Path(tmp) / "hang_doi_duyet.csv"
            empty_src = Path(tmp) / "empty.csv"
            bad_header = Path(tmp) / "bad_header.csv"
            extra_col = Path(tmp) / "extra_col.csv"

            write_csv(src, [make_row(site_id="SYN-CLI-1")])
            original_bytes = src.read_bytes()

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = rq.main([str(src), "-o", str(dst)])
            self.assertEqual(rc, 0)
            self.assertIn("Ưu tiên duyệt: 1", buf.getvalue())
            self.assertEqual(src.read_bytes(), original_bytes)

            with dst.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                self.assertEqual(tuple(reader.fieldnames or ()), rq.OUTPUT_FIELDS)
                out_rows = list(reader)
            self.assertEqual(len(out_rows), 1)
            self.assertEqual(out_rows[0]["trang_thai_duyet"], "chua_duyet")

            with self.assertRaises(ValueError):
                rq.write_review_queue(src, src)

            write_csv(empty_src, [])
            self.assertEqual(rq.write_review_queue(empty_src, dst), [])

            bad_header.write_text("site_id,ten\nSYN-1,A\n", encoding="utf-8-sig")
            with self.assertRaises(ValueError):
                rq.read_candidates(bad_header)

            extra_col.write_text(
                ",".join(INPUT_FIELDS) + "\n" + ",".join(["x"] * (len(INPUT_FIELDS) + 1)) + "\n",
                encoding="utf-8-sig",
            )
            with self.assertRaises(ValueError):
                rq.read_candidates(extra_col)


class AlleyTests(unittest.TestCase):
    def test_alley_is_not_a_main_street_match(self):
        self.assertNotEqual(
            rq._evaluate_street("25 Duy Tân", "duy tan", "ngach 123 duy tan", "")[1], "khop_duong"
        )


if __name__ == "__main__":
    unittest.main()
