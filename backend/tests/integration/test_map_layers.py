import psycopg
import pytest
from psycopg.rows import dict_row

from app.repositories import layers

pytestmark = pytest.mark.db


def test_map_page_and_ward_search(client):
    path = "/api/v1/pois"
    page = client.get(path, params={"ward": "TEST-A", "limit": 2}).json()
    assert page["total"] == 7 and len(page["features"]) == 2 and page["has_more"]
    end = client.get(path, params={"ward": "TEST-A", "offset": 7}).json()
    assert end["total"] == 7 and end["features"] == [] and not end["has_more"]
    assert client.get(path, params={"category": "cafe", "ward": "TEST-B"}).json()["total"] == 1


def test_street_layer(client):
    res = client.get("/api/v1/roads?ward=TEST-A&q=pho&highway=residential")
    assert res.status_code == 200 and res.json()["total"] == 0
    assert client.get("/api/v1/roads?bbox=105,22,106,21").status_code == 400


def test_alley_filter_preserves_accents_and_unnamed_service_ways(client, db_url, monkeypatch):
    with psycopg.connect(db_url, row_factory=dict_row) as db:
        db.execute("CREATE TEMP TABLE road_segments (LIKE public.road_segments INCLUDING DEFAULTS)")
        for i, (name, service) in enumerate(
            [
                ("Ngô Quyền", None),
                ("Ngõ 1", None),
                ("Ngách 1/2", None),
                (None, "alley"),
                ("Nghách 2", None),
                ("Hẻm 3", None),
                ("Ngọc Hà", None),
            ]
        ):
            db.execute(
                """INSERT INTO pg_temp.road_segments (osm_id,name,service,highway,geom,source_id)
                VALUES (%s,%s,%s,'residential',ST_GeomFromText(
                  'MULTILINESTRING((105.8 21,105.81 21.01))',4326),'test')""",
                (i, name, service),
            )
        monkeypatch.setattr(layers, "query_one", lambda sql, args: db.execute(sql, args).fetchone())
        path = "/api/v1/roads?alley=true&bbox=105.79,20.99,105.82,21.02"
        result = client.get(path).json()
        assert [f["properties"]["id"] for f in result["features"]] == [1, 2, 3, 4, 5]
        assert all(f["properties"]["alley"] for f in result["features"])
        assert client.get(path + "&q=ngo").json()["total"] == 1
        assert client.get(path + "&offset=4&limit=1").json()["features"][0]["properties"]["id"] == 5
