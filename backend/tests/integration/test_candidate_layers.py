import psycopg
import pytest

from pipelines.candidates import import_candidates
from pipelines.companies import import_sites, records

pytestmark = pytest.mark.db


def test_candidates_do_not_raise_verified_counts(db_url, tmp_path):
    path = tmp_path / "addresses.csv"
    head = "site_id,ten,dia_chi,osm_id,lon,lat,ma_xa_gis\n"
    path.write_text(head + "A,SYN,Warehouse,node/91,105.785,21.025,TEST-A\n", encoding="utf8")
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code='TEST-A'")
        import_sites(conn, records(path))
        for _ in range(2):
            assert import_candidates(conn, path, "osm") == 1
        assert conn.execute("SELECT count(*) FROM address_candidates").fetchone()[0] == 1
        assert conn.execute("SELECT review,geom FROM company_locations WHERE site_id='A'").fetchone() == (
            "pending",
            None,
        )
        path.write_text(head + "A,SYN,Warehouse,node/92,105.795,21.025,TEST-A\n", encoding="utf8")
        with pytest.raises(ValueError):
            import_candidates(conn, path, "osm")
        conn.execute("UPDATE company_locations SET address_norm='other' WHERE site_id='A'")
        assert conn.execute("SELECT count(*) FROM address_candidates").fetchone()[0] == 0


def test_candidates_endpoint(client):
    url = "/api/v1/companies/candidates"
    assert client.get(url + "?provider=osm").json()["total"] == 0
    assert client.get(url + "?bbox=invalid").status_code == 400
    assert client.get(url + "?provider=unknown").status_code == 422
