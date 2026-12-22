"""Check cross-layer contracts with synthetic records in a rollback transaction."""

import psycopg
import pytest
from psycopg.rows import dict_row

from app.api.v1.endpoints import companies, quality, wemap
from app.repositories import regions
from pipelines.companies import import_sites, records

pytestmark = pytest.mark.db


def test_directory_and_queue(db_url, monkeypatch, tmp_path):
    path = tmp_path / "synthetic.csv"
    path.write_text(
        "site_id,ten,dia_chi,ma_so\nX-1,Test,Phố Mẫu,0000000001\nX-2,Other,Phố Mẫu,0000000002\n", "utf8"
    )
    with psycopg.connect(db_url, row_factory=dict_row) as conn, conn.transaction(force_rollback=True):
        import_sites(conn, records(path))
        conn.execute("""INSERT INTO company_map_evidence
          (site_id,tier,method,label,reason,attribution,osm_ids,ward_code,geom)
          VALUES ('X-1','B','house_number','Test','test','OSM',ARRAY['node/1'],'TEST-A',ST_SetSRID(ST_Point(105.78,21.02),4326))""")

        def many(sql, args=None):
            return conn.execute(sql, args).fetchall()

        for module in (regions, quality, wemap, companies):
            monkeypatch.setattr(module, "query", many)
        monkeypatch.setattr(wemap, "query_one", lambda sql, args: conn.execute(sql, args).fetchone())
        hits = regions.search("pho mau", 8, "company")
        sample = {x["site_id"]: x for x in hits}
        assert sample["X-1"]["lng"] == 105.78 and sample["X-2"]["lng"] is None
        assert not sample["X-1"]["verified"]
        assert wemap.company(wemap.CompanyAction(site_id="X-1"))["reason"] == "not_requested"
        assert any(r["sites"] == 2 for r in wemap.queue(limit=100, offset=0)["results"])
        assert companies.enrichment("X-2", limit=1, offset=0)["results"][0]["candidate"]["verified"] is False
        report = quality.quality()
        assert report["summary"]["address_sites"] >= 1
        assert report["summary"]["sites"] == report["unassigned"]["sites"] + sum(
            r["sites"] for r in report["wards"]
        )
