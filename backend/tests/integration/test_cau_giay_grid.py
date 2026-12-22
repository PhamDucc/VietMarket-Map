import psycopg
import pytest

from pipelines.cau_giay_grid import build

pytestmark = pytest.mark.db


def test_grid_clipping_and_chain_holdout(db_url):
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        with pytest.raises(ValueError):
            build(conn)
        conn.execute("""INSERT INTO sources(source_id,name,license,geo_level)
            VALUES ('osm_pois','Test POI','test','test') ON CONFLICT DO NOTHING""")
        conn.execute("""INSERT INTO admin_units(geo_code,name,level,parent_code,geography_version,geom,source_id,valid_from)
            SELECT '00166','Synthetic','xa_phuong','01','VN-2025',geom,'test',CURRENT_DATE
              FROM admin_units WHERE geo_code='TEST-A'""")
        for i, (name, category) in enumerate(
            [
                ("Phê La (Mẫu)", "cafe"),
                ("Phê La (Mẫu)", "cafe"),
                ("Cà Phê Aha", "cafe"),
                ("Khác", "cafe"),
                ("Mẫu", "transit"),
                ("AHA Cafe", "office"),
            ]
        ):
            conn.execute(
                """INSERT INTO pois(osm_id,name,category,geom,source_id,verified)
                VALUES(%s,%s,%s,ST_SetSRID(ST_Point(105.785,21.025),4326),'osm_pois',false)""",
                (f"node/{900000 + i}", name, category),
            )
        grid, holdout, report = build(conn)
        assert len(holdout["features"]) == report["held_out"] == report["held_in_cells_with_anchors"] == 2
        assert {f["properties"]["name"] for f in holdout["features"]} == {"Phê La (Mẫu)", "Cà Phê Aha"}
        assert report["observations"] == {"anchors": 1, "offices": 1, "other_cafes": 1}
        cells = [f["properties"] for f in grid["features"]]
        assert len(cells) > 1 and all(c["population"] is None for c in cells)
        assert min(c["area_m2"] for c in cells) < 62500
        assert max(c["area_m2"] for c in cells) <= 62500.001
        assert 0 < report["area_share_with_anchors"] < 1
