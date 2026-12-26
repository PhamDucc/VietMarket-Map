import psycopg
import pytest
from psycopg.rows import dict_row

from app.repositories import layers


@pytest.mark.db
def test_scope_excludes_outliers_but_preserves_crossings(db_url, monkeypatch):
    with psycopg.connect(db_url, row_factory=dict_row) as db:
        db.execute("""CREATE TEMP TABLE admin_units AS
        SELECT '00123' AS geo_code,'01' AS parent_code,'VN-2025' AS geography_version,
        'xa_phuong' AS level, ST_MakeEnvelope(105,20,106,21,4326) AS geom""")
        db.execute("""CREATE TEMP TABLE road_segments AS
        SELECT n AS osm_id,'Ngõ 2' AS name,'residential' AS highway, null::text AS access,
        null::text AS foot,null::text AS oneway,null::text AS service, 'test' AS source_id,
        now() AS observed_at, ST_SetSRID(ST_MakeLine(ST_Point(x,20.5),ST_Point(107,20.5)),4326) AS geom
        FROM (VALUES (1,105.5),(2,106.5)) AS sample(n,x)""")
        db.execute("""CREATE TEMP TABLE pois AS
        SELECT osm_id AS id,name,'cafe' AS category,true AS verified,source_id,observed_at,
        ST_StartPoint(geom) AS geom FROM road_segments""")
        monkeypatch.setattr(layers, "query_one", lambda sql, params: db.execute(sql, params).fetchone())
        for kind in ("roads", "pois"):
            args = (kind, (104, 19, 108, 22), None, None, None, 1, 0)
            assert layers.layer(*args)["total"] == 2
            assert layers.layer(*args, hanoi_only=True)["total"] == 1
            for ward, expected in (("00123", 1), ("00345", 0)):
                page = layers.layer(
                    kind, None, ward, "Ngõ", None, 5, 0, alley=kind == "roads", hanoi_only=True
                )
                assert page["total"] == expected
