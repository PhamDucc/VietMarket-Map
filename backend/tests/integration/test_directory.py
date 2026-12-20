import psycopg
import pytest

from pipelines.companies import apply_outcomes, apply_points, import_sites, records

pytestmark = pytest.mark.db


def test_review_and_address_change(db_url, tmp_path):
    f = tmp_path / "sample.csv"
    f.write_text("site_id,ten,dia_chi,ma_so\n1,Quán 1,A,0000000001\n2,Quán 2,A,0000000002\n", encoding="utf8")
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code='TEST-A'")
        import_sites(conn, records(f))
        assert conn.execute("SELECT count(*) FROM companies").fetchone()[0] == 2
        props = {"site_id": "1", "ten": "Quán 1", "dia_chi": "A", "ma_xa_gis": "TEST-A", "bang_chung": "test"}
        point = {"type": "Point", "coordinates": [105.785, 21.025]}
        batch = {"features": [{"geometry": point, "properties": props}]}
        with pytest.raises(ValueError):
            apply_points(conn, batch)
        props["ma_so"] = "0000000002"
        with pytest.raises(ValueError):
            apply_points(conn, batch)
        props["ma_so"] = "0000000001"
        assert apply_points(conn, batch) == 1
        import_sites(conn, records(f))
        assert (
            conn.execute("SELECT review FROM company_locations WHERE site_id='1'").fetchone()[0] == "verified"
        )
        assert conn.execute("SELECT count(*) FROM location_reviews").fetchone()[0] == 1
        conn.execute("UPDATE company_locations SET address_norm='b' WHERE site_id='1'")
        assert conn.execute("SELECT review,geom FROM company_locations WHERE site_id='1'").fetchone() == (
            "pending",
            None,
        )
        with pytest.raises(ValueError):
            apply_points(conn, batch)
        props["dia_chi"] = "B"
        point["coordinates"] = [106, 21]
        with pytest.raises(ValueError):
            apply_points(conn, batch)


def test_directory_is_empty_by_default(client):
    assert client.get("/api/v1/companies?q=abc").json()["total"] == 0
    assert client.get("/api/v1/companies/coverage").json()["verified_share"] is None


def test_negative_outcomes_are_idempotent_and_checked(db_url, tmp_path):
    source = tmp_path / "negative.csv"
    header = "site_id,ten,dia_chi,review,bang_chung\n"
    source.write_text(header + "E3,Site,Address,unmatched,No exact point\n", encoding="utf8")
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        import_sites(conn, records(source))
        for _ in range(2):
            assert apply_outcomes(conn, source) == {"E3"}
        assert conn.execute("SELECT review,geom FROM company_locations WHERE site_id='E3'").fetchone() == (
            "unmatched",
            None,
        )
        assert conn.execute("SELECT count(*) FROM location_reviews WHERE site_id='E3'").fetchone()[0] == 1
        source.write_text(header + "E3,Site,Other,rejected,Mismatch\n", encoding="utf8")
        with pytest.raises(ValueError):
            apply_outcomes(conn, source)


def test_supplement_does_not_erase_known_company_status(db_url, tmp_path):
    path = tmp_path / "sources.csv"
    path.write_text(
        "site_id,ten,dia_chi,ma_so,tinh_trang\n1,Company,Original,0100000001,active\n2,Branch,Annex,0100000001,\n",
        encoding="utf8",
    )
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        import_sites(conn, records(path))
        assert conn.execute("SELECT name,status FROM companies WHERE tax_code='0100000001'").fetchone() == (
            "Company",
            "active",
        )
        assert (
            conn.execute("SELECT count(*) FROM company_locations WHERE tax_code='0100000001'").fetchone()[0]
            == 2
        )
