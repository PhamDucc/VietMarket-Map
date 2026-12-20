import psycopg
import pytest

from pipelines.screening import observations, publish

pytestmark = pytest.mark.db


def test_screening_snapshot(client, db_url, tmp_path):
    url = "/api/v1/scoring/screen"
    assert client.post(url, json={}).json()["eligible_count"] == 0
    assert client.post(url, json={"weights": {"unknown": 0}}).status_code == 422
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        conn.execute(
            "UPDATE admin_units SET parent_code='01',geography_version='VN-2025' WHERE geo_code='TEST-A'"
        )
        data = observations(conn)
        assert data["TEST-A", "anchors"] == 3 and data["TEST-A", "competition"] == 3
        path = tmp_path / "review.csv"
        header = "geo_code,metric,measured,collected_on,source,evidence\n"
        path.write_text(header + "TEST-A,competition,5,2025-10-12,example,checked\n", encoding="utf8")
        with pytest.raises(ValueError):
            publish(conn, "test", path, data)
        path.write_text(header + "TEST-A,competition,3,2025-10-12,example,checked\n", encoding="utf8")
        assert publish(conn, "test", path, data) == 1
        with pytest.raises(ValueError):
            publish(conn, "test", path, data)
