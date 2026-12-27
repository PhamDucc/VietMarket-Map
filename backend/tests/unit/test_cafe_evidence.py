"""Đối chiếu quán giữa các nguồn và ghép cửa hàng chính hãng. Dữ liệu ở đây là TỔNG HỢP."""

import json
import sqlite3
from contextlib import closing

import pytest
import shapely

from app.services import coffee_cache
from pipelines import cafe_evidence, open_market
from pipelines.location_match import businesses
from pipelines.market_expansion import SCHEMA


@pytest.mark.parametrize(
    ("a", "b", "same"),
    [
        ("Micasa - Tea & Coffee", "Micasa", True),
        ("Cộng Cà Phê", "CỘNG CAFE", True),
        ("Ơ Cafe", "Ơ Coffee", False),  # phần riêng quá ngắn thì không kết luận
        ("Story Café", "Story Coffee", True),
        ("Nón coffee", "Số 4 Hàng Non", False),
        ("Cà phê Hà Nội", "Coffee House Hanoi", False),
        ("Laika Café", "Highlands Coffee", False),
    ],
)
def test_names_match_on_their_distinctive_part(a, b, same):
    assert cafe_evidence.alike(a, b) is same


def test_second_source_must_be_near_and_recent_check_counts():
    points = {
        "00166": [
            dict(id="node/1", name="Quán Mẫu Một", source="osm", x=105.8, y=21.0),
            dict(id="node/2", name="Quán Mẫu Hai", source="osm", x=105.8, y=21.0),
            dict(id="node/3", name="", source="osm", x=105.8, y=21.0),
            dict(id="OV-1", name="Mẫu Một", source="market", x=105.8002, y=21.0),
        ]
    }
    osm = [
        dict(id="node/1", name="Quán Mẫu Một", x=105.8, y=21.0, checked="", takeaway="yes"),
        dict(id="node/2", name="Quán Mẫu Hai", x=105.8, y=21.0, checked="2026-05-20"),
    ]
    overture = [dict(name="Mẫu Một", x=105.8002, y=21.0), dict(name="Mẫu Hai", x=105.802, y=21.0)]
    result, wards = cafe_evidence.compare(points, osm, overture, [])
    assert result["node/1"]["second"] and not result["node/2"]["second"] and result["node/2"]["checked"]
    assert result["OV-1"]["second"] and result["node/1"]["takeaway"] == "yes"
    total = wards["00166"]["osm"]
    assert (total["total"], total["unnamed"], total["second"], total["supported"], total["gone"]) == (
        3,
        1,
        1,
        2,
        1,
    )


def shop(rid: str, x: float = 105.8, **change) -> dict:
    row = dict(id="circle_k_vn/" + rid, brand="Circle K", name="Circle K", branch="", kind="convenience")
    return row | dict(address="1 Phố Mẫu, Hà Nội", state="", x=x, y=21.0, observed="2026-12-12") | change


def test_official_shops_are_added_once_and_only_inside_hanoi():
    tree = shapely.STRtree([shapely.box(105.7, 20.9, 105.9, 21.1)])
    known = ("OV-1", 1, "retail", "retail", "convenience_store", "CircleK 24h", "", "", "", 105.8, 21.0)
    rows = [
        shop("1", x=105.8003),
        shop("2", x=105.82),
        shop("3", x=105.82),
        shop("4", x=105.83, address="Yên Phong, Bắc Ninh"),
        shop("5", x=106.5),
        shop("9", x=105.84) | dict(id="winmart_vn/9", state="HPG"),
    ]
    added, counts = open_market.chains(rows, [known], tree, [("00166", "Phường Mẫu")])
    assert [r[0] for r in added] == ["ATP-circle_k_vn/2"]
    assert counts == dict(chain_known=2, chain_new=1, chain_rejected=3)
    assert added[0][11] is None  # không tự đặt điểm tin cậy


def test_official_points_do_not_locate_companies():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO records(id,layer,lon,lat,score) VALUES ('OV-a','business',105.8,21,0.9)")
        db.execute("INSERT INTO records(id,layer,lon,lat) VALUES ('ATP-b','business',105.8,21)")
        db.execute(
            "INSERT INTO stats VALUES (?)", (json.dumps(dict(layers=[dict(key="business", points=2)])),)
        )
        assert [p.rid for p in businesses(db)] == ["OV-a"]


def test_missing_evidence_file_is_reported_as_none(tmp_path, monkeypatch):
    monkeypatch.setattr(coffee_cache, "DATA_DIR", tmp_path)
    assert coffee_cache.cross_check("00166") is None
