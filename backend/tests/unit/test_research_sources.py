import sqlite3

import pytest
import shapely as sh
from fastapi import HTTPException

from app.services import directory_map, market_insight, supply
from app.services.company_review import group_key
from app.services.location_audit import audit
from app.services.studio import Study, estimate


def test_sources_keep_flags_and_match_catchments(monkeypatch):
    points = [dict(id="A", x=105.81, y=21.0, source="osm"), dict(id="B", x=105.82, y=21.0, source="market")]
    monkeypatch.setattr(supply, "snapshot", lambda: dict(points={"01": points}, near=["B"]))
    monkeypatch.setattr(supply, "businesses", lambda: None)
    polygon = sh.geometry.mapping(sh.box(105.8, 20.9, 105.9, 21.1))
    for source, total in [("merged", 2), ("strict", 1)]:
        rows = [dict(ward="01", counts={"cafe": 1, "market": 4}, revision="1")]
        supply.replace_supply(rows, source)
        assert rows[0]["counts"] == {"cafe": total, "market": 4}
        zones = [dict(geometry=polygon, counts={"cafe": 0})]
        supply.apply_catchments(zones, source)
        assert supply.within(polygon, source, "cafe")["cafes"] == zones[0]["counts"]["cafe"] == total
    with pytest.raises(HTTPException):
        supply.within(polygon, "merged", "retail")
    assert len(points) == 2


def test_matching_snapshot_requires_identity_and_never_verifies(tmp_path, monkeypatch):
    path = tmp_path / "index.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("create table records(id,name,address,lon,lat,ward,method,subtype,layer)")
        db.executemany(
            "insert into records values(?,?,?,105.83,21,'00001','preferred','Khớp địa chỉ','additional')",
            [(i, "Cafe", "a" * 260) for i in ("a", "b", "c")],
        )
    monkeypatch.setattr(directory_map, "COVERAGE_INDEX", path)
    rows = [dict(site_id=i, name="Cafe", address="a" * 297, tier="R") for i in ("a", "b", "c")]
    rows[1]["name"] = "Other"
    rows[2].update(tier="V", longitude=105.84, latitude=21)
    directory_map.overlay(rows)
    assert rows[0]["mapped_id"] == "a" and rows[0]["numbered"]
    assert "mapped_id" not in rows[1]
    assert rows[2]["longitude"] == 105.84
    assert audit(rows, group_key) == {"estimate": 1, "missing": 1, "verified": 1}


def test_merged_coffee_does_not_replace_missing_baseline(monkeypatch):
    monkeypatch.setattr(supply, "cafes", lambda source: {"02": [{"id": "B"}]})
    monkeypatch.setattr(market_insight, "businesses", lambda: None)
    rows = [
        dict(ward=w, population=100, area_km2=1, counts={"market": 1} if w == "01" else None, revision="1")
        for w in ("01", "02", "03")
    ]
    supply.replace_supply(rows, "merged")
    estimate(Study(category="cafe", supply="merged"), rows)
    market_insight.insights(rows)
    assert rows[1]["competitors"] == 1
    # Có điểm khác nhưng nguồn không ghi quán nào: thiếu dữ liệu, không phải thị trường trống
    assert all(rows[0][k] is None for k in ("competitors", "per_10k", "per_km2", "gap", "opportunity"))
    for r in rows[1:]:
        assert r["pois"] == 0
        assert all(r[k] is None for k in ("per_10k", "per_km2", "gap", "opportunity", "demand"))


def test_no_observation_is_not_a_gap(monkeypatch):
    monkeypatch.setattr(market_insight, "businesses", lambda: None)
    r = dict(
        population=50,
        competitors=0,
        pois=0,
        ward="001",
        segments={},
        area_km2=2,
        orders=None,
        demand=None,
        per_10k=None,
    )
    market_insight.insights([r])
    assert r["gap"] is None and r["opportunity"] is None and r["outlets"] is None
