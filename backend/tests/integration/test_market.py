"""Real PostGIS geometry on isolated source tables. No network or local Hanoi data."""

import psycopg
import pytest
from psycopg.rows import dict_row
from shapely.geometry import Point, shape

from app.api.v1.endpoints import research
from app.services import market_area, market_gaps, recommendations

pytestmark = pytest.mark.db


def test_screening_postgis(db_url, monkeypatch):
    with psycopg.connect(db_url, row_factory=dict_row) as conn:
        conn.execute("""
        CREATE TEMP TABLE admin_units AS
         SELECT geo_code,geo_code AS name,'01' AS parent_code,'VN-2025' AS geography_version,'xa_phuong' AS level,
                ST_MakeEnvelope(x,21,x+0.01,21.01,4326) AS geom
         FROM (VALUES ('00001',105.78),('00002',105.79)) AS w(geo_code,x);
        CREATE TEMP TABLE indicator_values AS
         SELECT geo_code,'hn_plan' AS source_id,'2025' AS period,'population' AS indicator_id,
            geography_version,1000 AS value FROM admin_units;
        CREATE TEMP TABLE pois AS
         SELECT id,'osm_pois' AS source_id,'Cafe A' AS name,category,ST_SetSRID(ST_Point(x,21.005),4326) AS geom
         FROM (VALUES (1,'cafe',105.785),(2,'office',105.795),(3,'cafe',105.79)) AS p(id,category,x);
        CREATE TEMP TABLE road_segments AS
         SELECT 1 AS osm_id,'osm_roads' AS source_id,'residential' AS highway,'Test' AS name,
                NULL::text AS access,NULL::text AS foot,
                ST_GeomFromText('MULTILINESTRING ((105.7801 21.005,105.7899 21.005))',4326) AS geom;
        """)

        def many(sql, params=None):
            return conn.execute(sql, params).fetchall()

        def one(sql, params=None):
            return conn.execute(sql, params).fetchone()

        for module in (market_gaps, market_area, recommendations):
            monkeypatch.setattr(module, "query", many)
        for module in (market_area, recommendations):
            monkeypatch.setattr(module, "query_one", one)
        gaps = market_gaps.analyze_market_gaps(market_gaps.load_ward_poi_stats("cafe"))
        assert gaps["benchmark"]["total_observed"] == 1
        monkeypatch.setattr(research, "query_one", one)
        monkeypatch.setattr(research, "market_gaps", lambda *_: gaps)
        crowded = research.insights("00001")
        assert crowded["observations"]["cafe_labels"] == [{"label": "Cafe A", "listings": 1}]
        assert not crowded["hypotheses"]
        missing = research.insights("00002")
        assert missing["supply_status"] == "insufficient" and missing["competition"]["comparison"] is None
        assert (
            missing["hypotheses"][0]["hypothesis"]
            == missing["demand_evidence"]["hypotheses"][0]["need_hypothesis"]
        )
        assert gaps["results"][0]["geo_code"] == "00002"
        assert gaps["results"][0]["gap"] == 0.5
        market_area.check_center(105.785, 21.005)
        output = recommendations.recommend(
            recommendations.Recommend(ward="00001", spacing_m=100, radius_m=300)
        )
        assert output["eligible_count"] >= 1 and output["results"]
        for point in output["results"]:
            assert 105.78 < point["lng"] < 105.79
            # Circles can cover the POI on a ward border even though gaps exclude it.
            circle = shape(point["geometry"])
            expected = sum(circle.covers(Point(x, 21.005)) for x in (105.785, 105.79))
            assert point["indicators"]["competition"] == expected
            assert point["indicators"]["access"] > 0
            assert point["population_estimate"] > 0
        for foot in ("use_sidepath", "destination", "permit", "no"):
            conn.execute("UPDATE road_segments SET foot=%s", (foot,))
            assert recommendations.candidates("00001", 300, 250) == []
        conn.execute("UPDATE road_segments SET access='private',foot=NULL")
        assert recommendations.candidates("00001", 300, 250) == []
