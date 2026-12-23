import gzip
import json

import pytest
import shapely as sh

from pipelines.hanoi_localities import locality_key, read_places, sample, village_keys


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Xã Văn Tự, Huyện Phú Xuyên", "10273"),
        ("Xã Vân Từ, Huyện Phú Xuyên", "10330"),
        ("Xã Van Tu, Huyện Phú Xuyên", None),
        ("Xã Văn Tự, Huyện Thường Tín", None),
        ("Xã Hòa Phú, Huyện Chương Mỹ", "10096"),
        ("Xã Hoà Phú, Huyện Ứng Hoà", "10417"),
        ("Xã Nghĩa Hương, Huyện Quốc Oai", "09910"),
        ("Xã Hòa Xá, Huyện Ứng Hòa", "10417"),
        ("Xã Kim Thư, Huyện Thanh Oai", None),
        ("Xã Thạch Hòa, Huyện Thạch Thất", None),
        ("Khu CNC Hoà Lạc, Xã Thạch Hòa, Huyện Thạch Thất", "09988"),
        ("Thôn Từ Châu, Xã Liên Châu, Huyện Thanh Oai", "10180"),
    ],
)
def test_district_qualified_lookup(source, expected):
    match = locality_key(source + ", Hà Nội, Việt Nam")
    assert (match[0] if match else None) == expected
    assert not locality_key(source + ", Hải Phòng")


def test_villages_use_complete_tokens():
    assert village_keys("Xóm A, thôn 5, Xã Cộng Hòa", "cộng hòa") == {"thôn 5 xã cộng hòa"}
    assert "thôn rùa hạ" not in village_keys("Thôn Rùa Hạ 2, xã Thanh Thùy", "thanh thùy")


def test_ambiguous_and_unrelated_landmarks(tmp_path):
    addr = "Thôn Dư Dụ, Xã Thanh Thùy, Huyện Thanh Oai, Hà Nội"
    rows = [("1", addr, "one")]
    wards = {"10144": sh.box(105, 20, 106, 21)}

    def read(points):
        with gzip.open(tmp_path / "hanoi_landmarks.jsonl.gz", "wt", encoding="utf8") as out:
            for n, (kind, cat, name, lon) in enumerate(points, 1):
                print(json.dumps([f"node/{n}", kind, cat, [name], "", "", lon, 20.45]), file=out)
        return read_places(tmp_path, wards, rows)

    candidates = [("amenity", "school", "Thanh Thùy", 105.4), ("place", "hamlet", "Thôn Dư Dụ", 106)]
    assert read(candidates) == {}
    candidates.append(("place", "hamlet", "Thôn Dư Dụ", 105.4))
    assert sample(rows, read(candidates))[0][3] == "node/3"
    candidates.append(("place", "hamlet", "Thôn Dư Dụ", 105.6))
    assert sample(rows, read(candidates))[0][3] is None


def test_priority_and_identity():
    def entry(sid, place, key):
        return sid, f"Xã {place}, Huyện Sóc Sơn, Hà Nội", key

    rows = [entry(str(i), "Hồng Kỳ", str(i)) for i in range(10)]
    rows.append(entry("99", "Bắc Sơn", "0"))
    result = sample(rows, {("00385", "bắc sơn"): ("node/5", "Bắc Sơn", 105.4, 21.2)})
    assert len(result) == 5 and result[0][0] == "99"
    assert all(v[0] != "0" for v in result)
    assert sample([("X", "Khu CNC Hòa Lạc, xã Thạch Hòa, huyện Thạch Thất, Hà Nội", "X")], {}) == []
