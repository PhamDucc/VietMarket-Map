import psycopg
import pytest

from pipelines.candidates import import_candidates
from pipelines.companies import apply_points, import_sites, records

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


def test_verified_registration_excludes_only_its_own_duplicate(db_url, tmp_path, monkeypatch):
    from psycopg.rows import dict_row

    from app.api.v1.endpoints.companies import address_candidates
    from app.repositories import layers

    path = tmp_path / "directory.csv"
    path.write_text(
        "site_id,ten,dia_chi,ma_so,osm_id,lon,lat,ma_xa_gis\n"
        "A,SYN,Building,0000000001,node/91,105.785,21.025,TEST-A\n"
        "B,SYN,Building,0000000001,node/91,105.785,21.025,TEST-A\n"
        "C,OTHER,Building,0000000002,node/91,105.785,21.025,TEST-A\n",
        encoding="utf8",
    )
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code='TEST-A'")

        def query(sql, values):
            with conn.cursor(row_factory=dict_row) as cur:
                return cur.execute(sql, values).fetchone()

        monkeypatch.setattr(layers, "query_one", query)
        import_sites(conn, records(path))
        assert import_candidates(conn, path, "osm") == 3
        assert address_candidates(limit=50, offset=0)["total"] == 3
        props = dict(
            site_id="A",
            ten="SYN",
            ma_so="0000000001",
            dia_chi="Building",
            ma_xa_gis="TEST-A",
            bang_chung="test",
        )
        apply_points(
            conn,
            dict(
                features=[dict(properties=props, geometry=dict(type="Point", coordinates=[105.785, 21.025]))]
            ),
        )
        result = address_candidates(limit=50, offset=0)
        assert [f["properties"]["site_id"] for f in result["features"]] == ["C"]


def test_candidates_endpoint(client):
    url = "/api/v1/companies/candidates"
    assert client.get(url + "?provider=osm").json()["total"] == 0
    assert client.get(url + "?bbox=invalid").status_code == 400
    assert client.get(url + "?provider=unknown").status_code == 422
