import gzip
import json

import psycopg
import pytest
from psycopg.rows import dict_row

from app.api.v1.endpoints import companies
from app.api.v1.endpoints.companies import company_map
from app.repositories import layers
from pipelines.companies import import_sites, records
from pipelines.company_map import load

pytestmark = pytest.mark.db


def test_map_preserves_review_and_identity(db_url, tmp_path, monkeypatch):
    directory = tmp_path / "directory.csv"
    directory.write_text(
        "site_id,ten,dia_chi,ma_so\n1,Test,Phố Mẫu,0000000001\n2,Test,Phố Mẫu,0000000001\n3,Other,Nearby,\n4,Other,Other,\n",
        "utf8",
    )
    path = tmp_path / "map.jsonl.gz"
    base = dict(
        ward_code="TEST-A",
        tier="B",
        method="house_number",
        osm_ids=["node/1"],
        attribution="OSM",
        reason="thieu_tuyen",
        label="Test",
        wkt="POINT (105.785 21.025)",
    )
    items = [
        dict(site_id=sid, ten=name, dia_chi=address, ma_so=reg, location=base.copy())
        for sid, reg, name, _, address, *_ in records(directory)
    ]
    items[1]["location"].update(tier="C")
    items[2]["location"].update(tier="R", method="street", wkt="LINESTRING (105.784 21.025,105.786 21.025)")
    items[3]["location"].update(
        tier="I",
        method="interpolation",
        reason="noi_suy_cung_chan_le",
        span_m=10,
        distance_m=12,
        osm_ids=["node/1", "node/2"],
    )
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):

        def query(sql, values):
            with conn.cursor(row_factory=dict_row) as cur:
                return cur.execute(sql, values).fetchone()

        monkeypatch.setattr(layers, "query_one", query)
        monkeypatch.setattr(companies, "query_one", query)
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code='TEST-A'")
        import_sites(conn, records(directory))

        def refresh(batch):
            with gzip.open(path, "wt", encoding="utf8") as out:
                for entry in batch:
                    print(json.dumps(entry), file=out)
            return load(conn, path)

        def page(**kwargs):
            return company_map(limit=1, offset=0, **kwargs)

        for _ in range(2):
            assert refresh(items) == {"B": 1, "C": 1, "R": 1, "I": 1}
        assert page()["total"] == 1
        assert page(tier=["B", "C"], q="pho mau", ward="TEST-A")["has_more"]
        assert page(tier=["B", "C"], q="0000000001")["total"] == 2
        assert page(tier=["R"])["features"][0]["geometry"]["type"] == "LineString"
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code='TEST-B'")
        conn.execute("""UPDATE company_map_evidence SET ward_code=NULL,geom=ST_GeomFromText(
                     'LINESTRING(105.785 21.025,105.795 21.025)',4326) WHERE site_id='3'""")
        stats = companies.map_coverage()
        summary = stats["summary"]
        assert summary["sites"] == sum(r["sites"] for r in stats["by_ward"]) == 4
        assert summary["default_sites"] == summary["default_positions"] == 1
        assert summary["address_positions"] == 1 and summary["address_sites"] == 3
        assert summary["reference_sites"] == 1 and summary["tiers"]["R"] == 1
        assert stats["by_ward"][-1]["ward_code"] is None
        assert companies.map_coverage(q="pho mau")["summary"]["sites"] == 2
        assert companies.map_coverage(ward="TEST-B")["summary"]["sites"] == 1
        for ward in ("TEST-A", "TEST-B"):
            assert page(tier=["R"], ward=ward)["total"] == 1
        assert page(tier=["R"], ward="missing")["total"] == 0
        assert page(tier=["I"])["features"][0]["properties"]["verified"] is False
        assert page(tier=["I"], bbox="105.70,21.01,105.72,21.06")["total"] == 0
        assert conn.execute(
            "SELECT count(*) FROM company_locations WHERE geom IS NOT NULL AND site_id IN ('1','2','3','4')"
        ).fetchone() == (0,)
        with pytest.raises(ValueError, match="Stale"):
            refresh([items[0], dict(items[1], ma_so="0000000002")])
        with pytest.raises(ValueError, match="outside"):
            refresh([dict(items[0], location=dict(base, wkt="POINT (105.8 21.03)"))])
        assert page()["total"] == 1
        conn.execute("""UPDATE company_locations SET review='verified',ward_code='TEST-A',evidence='checked',
                        geom=ST_SetSRID(ST_Point(105.785,21.025),4326) WHERE site_id='1'""")
        assert page(tier=["B", "C"])["total"] == 0
        tiers = companies.map_coverage()["summary"]["tiers"]
        assert tiers["V"] == 1 and tiers["B"] == tiers["C"] == 0
        assert page()["features"][0]["properties"]["tier"] == "V"
        conn.execute("UPDATE company_locations SET review='rejected' WHERE site_id='3'")
        assert page(tier=["R"])["total"] == 0
        conn.execute("UPDATE company_locations SET name='changed' WHERE site_id='4'")
        assert page(tier=["I"])["total"] == 0
        refresh([items[0], dict(items[1], location=None)])
        assert conn.execute("SELECT count(*) FROM company_map_evidence WHERE site_id='2'").fetchone() == (0,)


def test_routes(client):
    url = "/api/v1/companies/map"
    assert client.get(url + "?tier=A&tier=B").status_code == 200
    assert client.get(url + "?tier=X").status_code == 422
    empty = client.get(url + "/coverage?q=no-such-company").json()
    assert empty["summary"]["sites"] == 0 and empty["by_ward"] == []
    assert client.get(url + "/coverage?bbox=bad").status_code == 400
    assert client.get(url + "?bbox=oops").status_code == 400
    assert client.get(url + "?limit=2001").status_code == 422
