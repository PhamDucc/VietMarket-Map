import json

import psycopg
import pytest
from psycopg.rows import dict_row

from app.api.v1.endpoints import locations
from app.repositories import regions, stats
from app.services import regions as region_service
from pipelines.load.osm import load_boundaries

pytestmark = pytest.mark.db


def test_demo_fallback_and_boundary_isolation(db_url, monkeypatch):
    with psycopg.connect(db_url, row_factory=dict_row) as conn, conn.transaction(force_rollback=True):
        monkeypatch.setattr(stats, "query_one", lambda sql, args: conn.execute(sql, args).fetchone())
        monkeypatch.setattr(locations, "query", lambda sql, args: conn.execute(sql, args).fetchall())
        monkeypatch.setattr(locations, "count_in_polygon", lambda g: {"counts": {}})
        g = json.dumps(
            {
                "type": "Polygon",
                "coordinates": [
                    [
                        [105.784, 21.024],
                        [105.786, 21.024],
                        [105.786, 21.026],
                        [105.784, 21.026],
                        [105.784, 21.024],
                    ]
                ],
            }
        )
        ref = stats.population_in_polygon(g)
        assert ref and ref["pop_est"] > 0
        conn.execute("UPDATE admin_units SET level='demo' WHERE level='xa_phuong'")
        assert stats.population_in_polygon(g) == ref
        assert len(locations.analyze(locations.Location(lng=105.785, lat=21.025))["rings"]) == 2
        conn.execute(
            "UPDATE admin_units SET level='xa_phuong',geography_version='VN-2025' WHERE geo_code='TEST-B'"
        )
        assert stats.population_in_polygon(g) is None
        with pytest.raises(ValueError, match="separate database"):
            load_boundaries(conn, [{"geo_code": "OTHER"}])


def test_levels_above_and_below(db_url, monkeypatch):
    with psycopg.connect(db_url, row_factory=dict_row) as conn, conn.transaction(force_rollback=True):
        monkeypatch.setattr(regions, "query", lambda sql, args: conn.execute(sql, args).fetchall())
        monkeypatch.setattr(regions, "query_one", lambda sql, args: conn.execute(sql, args).fetchone())
        for code, level, parent in (("VN", "quoc_gia", None), ("01", "tinh", "VN")):
            conn.execute(
                "INSERT INTO admin_units(geo_code,name,level,parent_code,geom) "
                "SELECT %s,%s,%s,%s,geom FROM admin_units WHERE geo_code='TEST-A'",
                (code, code, level, parent),
            )
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code LIKE 'TEST-%%'", ())
        assert [r["geo_code"] for r in regions.parents("TEST-A")] == ["VN", "01"]
        assert regions.children("01") == {"level": "xa_phuong", "total": 2}
        assert regions.parents("VN") == [] and regions.children("TEST-A") is None


def test_province_outline_is_lighter_but_keeps_islands(db_url, monkeypatch):
    """Đường bờ răng cưa khoảng 30 m cùng một đảo nhỏ: cấp tỉnh bỏ răng cưa, xã giữ nguyên, đảo luôn còn."""
    coast = [[105 + i / 1000, 20 + (0.0003 if i % 2 else 0)] for i in range(101)]
    mainland = [*coast, [105.1, 20.1], [105, 20.1], [105, 20]]
    islet = [[106, 20], [106.0004, 20], [106.0004, 20.0004], [106, 20.0004], [106, 20]]
    shape = json.dumps({"type": "MultiPolygon", "coordinates": [[mainland], [islet]]})
    with psycopg.connect(db_url, row_factory=dict_row) as conn, conn.transaction(force_rollback=True):
        monkeypatch.setattr(regions, "query", lambda sql, args: conn.execute(sql, args).fetchall())
        for level in ("tinh", "xa_phuong"):
            conn.execute(
                "INSERT INTO admin_units(geo_code,name,level,parent_code,geom) "
                "VALUES (%s,%s,%s,'THU',ST_SetSRID(ST_GeomFromGeoJSON(%s),4326))",
                (f"THU-{level}", level, level, shape),
            )
        got = {r["level"]: r["geometry"]["coordinates"] for r in regions.with_geometry(parent="THU")}
    assert {level: len(parts) for level, parts in got.items()} == {"tinh": 2, "xa_phuong": 2}
    assert len(got["tinh"][0][0]) < 10 < 100 < len(got["xa_phuong"][0][0])


@pytest.mark.parametrize(
    "level,n_poi,known",
    [("tinh", 0, False), ("quoc_gia", 9, False), ("tinh", 9, True), ("xa_phuong", 0, True)],
)
def test_uncollected_areas_are_missing_not_zero(level, n_poi, known):
    row = {
        "geo_code": "X",
        "level": level,
        "area_km2": 2.0,
        "population": 10,
        "n_poi": n_poi,
        "n_verified": 0,
    }
    row |= {
        "n_cafe": 0,
        "n_education": 0,
        "n_office": 0,
        "n_transit": 0,
        "pop_status": None,
        "demand_index": None,
    }
    region_service._densities(row)
    assert (row["cafe_density"] is not None, row["n_cafe"] is not None) == (known, known)
    assert any("mới thu thập trong Hà Nội" in n for n in region_service.data_notes(row)) != known


def test_ward_without_recorded_cafes_is_missing_not_zero():
    row = {"geo_code": "00562", "level": "xa_phuong", "geography_version": "VN-2025", "area_km2": 2.0}
    row |= {"population": 10, "pop_status": "reference", "demand_index": None, "n_poi": 5, "n_verified": 0}
    row |= {"n_cafe": 0, "n_education": 4, "n_office": 0, "n_transit": 1}
    region_service._densities(row)
    assert row["n_cafe"] is None and row["cafe_density"] is None
    assert row["n_office"] == 0 and row["anchor_density"] == 2.5
    assert any("không có nghĩa là không có quán" in n for n in region_service.data_notes(row))
