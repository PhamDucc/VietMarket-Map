import psycopg
import pytest

from pipelines.candidates import import_candidates
from pipelines.companies import import_sites, records
from pipelines.poi_links import link

pytestmark = pytest.mark.db


def test_refresh_and_link(db_url, tmp_path):
    head = "site_id,ten,dia_chi,osm_id,lon,lat,ma_xa_gis,phuong_phap\n"
    path = tmp_path / "inputs.csv"
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code='TEST-A'")
        for n in (1, 2):
            path.write_text(
                head + f"A,SYN,Warehouse,node/{n},105.785,21.025,TEST-A,house_number\n", encoding="utf8"
            )
            import_sites(conn, records(path))
            import_candidates(conn, path, "osm", replace=True)
        assert conn.execute(
            "SELECT external_id,method FROM address_candidates WHERE site_id='A'"
        ).fetchall() == [("node/2", "house_number")]
        conn.execute("""INSERT INTO pois(osm_id,name,category,geom,source_id,verified)
            VALUES ('node/9112','Shop','cafe',ST_SetSRID(ST_Point(105.785,21.025),4326),'test',false)""")
        path.write_text(
            "site_id,site_name,osm_id,poi_name,evidence\nA,SYN,node/9112,Shop,synthetic\n", encoding="utf8"
        )
        with pytest.raises(ValueError):
            link(conn, path)
        conn.execute("""UPDATE company_locations SET review='verified',evidence='sample',ward_code='TEST-A',
            geom=ST_SetSRID(ST_Point(105.785,21.025),4326) WHERE site_id='A'""")
        assert link(conn, path) == 1
        assert conn.execute("SELECT link_evidence FROM company_locations WHERE site_id='A'").fetchone() == (
            "synthetic",
        )
        conn.execute("UPDATE pois SET name='Other' WHERE osm_id='node/9112'")
        assert conn.execute(
            "SELECT poi_id,link_evidence FROM company_locations WHERE site_id='A'"
        ).fetchone() == (None, None)
