"""Nạp dữ liệu mở: lọc điểm Overture, bảng dân số tỉnh, phép kiểm số lượng. Dữ liệu ở đây là TỔNG HỢP."""

import json
import sqlite3
import zipfile
from contextlib import closing

import pytest
import shapely

from pipelines import open_market, province_population
from pipelines.location_match import businesses
from pipelines.market_expansion import SCHEMA

CAFE = ["food_and_drink", "non_alcoholic_beverage_venue", "coffee_shop"]


def place(rid: str, x: float = 105.8, **change) -> list:
    row = dict(name="Quán " + rid, address="1 Phố Mẫu", score=0.9, kind="coffee_shop", tree=CAFE, x=x, y=21.0)
    row |= dict(status=None, dataset="meta", license="CDLA-Permissive-2.0", observed="2026-12-07", brand=None)
    return [rid, *(row | change).values()]


def select(*rows: list):
    tree = shapely.STRtree([shapely.box(105.7, 20.9, 105.9, 21.1)])
    records, counts = open_market.select(rows, tree, [("00166", "Phường Mẫu")])
    return {r[0]: r for r in records}, counts


def test_only_confident_open_places_inside_hanoi_are_kept():
    records, counts = select(
        place("a"),
        place("b", score=0.5),
        place("c", status="permanently_closed"),
        place("d", x=106.5),
        place("e", x=105.81, kind="lake", tree=["geographic_entities"]),
    )
    assert list(records) == ["OV-a"] and counts["REJECTED"] == 4
    assert records["OV-a"][2:5] == ("food", "food", "coffee_shop") and records["OV-a"][-1] == 0


def test_contacts_and_cell_codes_are_not_kept():
    records, _ = select(place("a", name="Quán A 0912345678", address="8f415dc5b54b59a"))
    assert records["OV-a"][5] == "Quán A [ẩn]" and records["OV-a"][6] == ""


def test_default_pin_shared_by_many_places_is_dropped():
    stacked = [place(f"s{i}") for i in range(open_market.MAX_STACK + 1)]
    records, counts = select(*stacked, place("z", x=105.82))
    assert list(records) == ["OV-z"] and counts["stacked_position"] == len(stacked)


def test_same_name_nearby_is_one_place():
    records, counts = select(
        place("a", name="Cà Phê Mẫu", score=0.8),
        place("b", name="cà phê mẫu", x=105.8003),
        place("c", name="Cà Phê Mẫu", x=105.81),
    )
    assert list(records) == ["OV-b", "OV-c"] and counts["POSSIBLE_DUPLICATE"] == 1


def test_team_package_is_never_overwritten(tmp_path):
    (tmp_path / "processed").mkdir()
    target = tmp_path / "processed/market_expansion.sqlite"
    with closing(sqlite3.connect(target)) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO stats VALUES (?)", (json.dumps(dict(layers=[])),))
        db.commit()
    before = target.read_bytes()
    with pytest.raises(SystemExit):
        open_market.build(tmp_path, apply=True)
    assert target.read_bytes() == before


def test_truncated_catalogue_is_rejected():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO records(id,layer,lon,lat) VALUES ('a','business',105.8,21)")
        db.execute(
            "INSERT INTO stats VALUES (?)", (json.dumps(dict(layers=[dict(key="business", points=2)])),)
        )
        with pytest.raises(ValueError, match="business"):
            businesses(db)
        db.execute("UPDATE stats SET payload=?", (json.dumps(dict(layers=[dict(key="business", points=1)])),))
        assert len(businesses(db)) == 1


def test_province_table_is_converted_from_thousands(tmp_path):
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    strings = ["2025", "Dân số trung bình (Nghìn người)", "CẢ NƯỚC", "TP. Hồ Chí Minh"]
    cells = [("s", 0)], [("s", 1)], [("s", 2), ("n", "13803.8")], [("s", 3), ("n", "13803.8")]
    body = "".join(
        "<row>" + "".join(f'<c t="{t}"><v>{v}</v></c>' for t, v in row) + "</row>" for row in cells
    )
    path = tmp_path / "bang.xlsx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "xl/sharedStrings.xml",
            f"<sst {ns}>" + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>",
        )
        z.writestr("xl/worksheets/sheet.xml", f"<worksheet {ns}><sheetData>{body}</sheetData></worksheet>")
    period, table = province_population.read(path)
    assert period == "2025" and table["tp. ho chi minh"] == 13_803_800
    assert province_population.key("Thành phố Hồ Chí Minh") == province_population.key("TP. Hồ Chí Minh")
    with pytest.raises(ValueError, match="34 tỉnh"):
        province_population.match([("79", "Thành phố Hồ Chí Minh")], table)
