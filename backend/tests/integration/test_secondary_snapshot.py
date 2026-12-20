import psycopg
import pytest

from pipelines.secondary import poi_counts, snapshot

pytestmark = pytest.mark.db


def test_secondary_grouping_and_guard(db_url):
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        conn.execute(
            "UPDATE admin_units SET parent_code='01',geography_version='VN-2025' WHERE geo_code='TEST-A'"
        )
        before = poi_counts(conn)
        for kind in ["cafe", "transit"]:
            for i in (0, 1):
                conn.execute(
                    """INSERT INTO pois(osm_id,name,category,geom,source_id,verified)
                    VALUES (%s,'New test spot',%s,ST_SetSRID(ST_Point(%s,21.025),4326),'test',false)""",
                    (f"test-{kind}-{i}", kind, 105.785 + i / 100000),
                )
        after = poi_counts(conn)
        for label, n in (("competition", 1), ("anchors", 2)):
            key = ("TEST-A", label)
            assert after[key] == before.get(key, 0) + n
        with pytest.raises(ValueError):
            snapshot(conn, {"snapshot": "2025-12-01", "counts": {"roads": 1, "pois": 2}})
        assert conn.execute(
            "SELECT count(*) FROM market_measurements WHERE study='secondary-2025-12-01'"
        ).fetchone() == (0,)


def test_no_snapshot_keeps_missing_and_reference_set(client):
    response = client.get("/api/v1/scoring/secondary?codes=00166")
    assert response.status_code == 200
    data = response.json()
    assert data["study"] is None
    assert not data["survey_used"]
    assert data["eligible_count"] == 0
