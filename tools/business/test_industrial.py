import unittest

from industrial import normalize_rows


class AnnexTests(unittest.TestCase):
    def test_group_and_tax_fields(self):
        rows = [
            {"B": "I", "C": "KCN A"},
            {"A": "1", "B": "1", "C": "Test", "E": "123456789"},
            {"A": "2", "B": "2", "C": "Test2", "E": "'0100000000", "D": "Lô 1"},
            {"B": "2", "C": "CỘNG"},
            {"A": "3", "B": "3", "C": "Test3", "D": "0000000001", "E": "Example industry"},
        ]
        a, b, c = list(normalize_rows(rows))
        self.assertEqual(a["ma_so"], "")
        self.assertEqual(a["bo_qua"], "1")
        self.assertEqual(b["ma_so"], "0100000000")
        self.assertEqual(b["khu"], "KCN A")
        self.assertEqual(c["dia_chi"], "")
        self.assertIn("kiem_tra_cot", c["ghi_chu"])
