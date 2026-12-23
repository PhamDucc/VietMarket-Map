"""Test navigation hints in isolation, including rollback and identity changes."""

import gzip
import json

import psycopg
import pytest
from psycopg.rows import dict_row

from app.api.v1.endpoints import guides
from app.repositories import layers
from pipelines.companies import import_sites, records
from pipelines.company_guides import checked, load


def entrance():
    return dict(
        site_id="1",
        ten="Test",
        dia_chi="Ngõ Mẫu",
        ma_so="0000000001",
        tier="G",
        method="lane_entrance",
        ward_code="TEST-A",
        lon=105.785,
        lat=21.025,
        length_m=51.98,
        label="Ngõ Mẫu",
        verified=False,
        is_address=False,
        recovered=False,
        footprints=3,
        route="LINESTRING(105.785 21.025,105.7855 21.025)",
        way_ids=["way/1"],
        osm_ids=["way/2"],
        span_m=None,
        attribution="OSM",
    )


def middle():
    return dict(entrance(), tier="F", method="lane_representative", osm_ids=["way/1"], lon=105.78525)


@pytest.mark.parametrize(
    "row",
    [
        dict(middle(), lon=105.7854),
        dict(middle(), recovered=True),
        dict(entrance(), verified=True),
        dict(entrance(), ma_so=None),
        dict(entrance(), osm_ids=["way/1"]),
        dict(entrance(), lon=105.78525),
        dict(entrance(), lat=float("nan")),
        dict(entrance(), method="alley_number"),
        dict(middle(), length_m=104),
    ],
)
def test_invalid_guide(row):
    with pytest.raises(ValueError):
        checked(row)


@pytest.mark.db
def test_guide_layers(db_url, tmp_path, monkeypatch):
    directory = tmp_path / "sites.csv"
    directory.write_text("site_id,ten,dia_chi,ma_so\n1,Test,Ngõ Mẫu,0000000001\n2,Other,Ngách Mẫu,\n", "utf8")
    path = tmp_path / "guides.jsonl.gz"
    other = dict(entrance(), site_id="2", ten="Other", dia_chi="Ngách Mẫu", ma_so="", recovered=True)
    lead = dict(other, tier="Q", method="alley_number", osm_ids=["node/2"])
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):

        def query(sql, values):
            with conn.cursor(row_factory=dict_row) as cur:
                return cur.execute(sql, values).fetchone()

        monkeypatch.setattr(layers, "query_one", query)
        monkeypatch.setattr(guides, "query_one", query)
        conn.execute(
            "UPDATE admin_units SET parent_code='01', geography_version='VN-2025' WHERE geo_code='TEST-A'"
        )
        import_sites(conn, records(directory))

        def publish(*batch, apply=True):
            with gzip.open(path, "wt", encoding="utf8") as out:
                for item in batch:
                    print(json.dumps(item), file=out)
            return load(conn, path, apply=apply)

        publish(entrance(), apply=False)
        assert guides.coverage()["features"] == 0
        publish(dict(entrance(), lon=105.78, route="LINESTRING(105.78 21.025,105.7805 21.025)"))
        assert guides.coverage()["features"] == 1
        for _ in range(2):
            assert publish(entrance(), middle(), other, lead) == {"G": 2, "Q": 1, "F": 1}
        assert guides.coverage()["distinct_sites"] == 1
        assert guides.coverage(include_recovered=True)["features"] == 3
        assert guides.coverage(tier=["Q"])["features"] == 0
        assert guides.coverage(tier=["Q"], include_recovered=True)["features"] == 1
        page = guides.guides(q="ngo mau", ward="TEST-A", limit=1, offset=0)
        props = page["features"][0]["properties"]
        assert page["has_more"] and props["route"] and props["tier"] == "F"
        assert not props["verified"] and not props["is_address"]
        assert guides.coverage(bbox="105.1,21.1,105.2,21.2")["features"] == 0
        for bad in [
            (other, middle()),
            (dict(entrance(), ten="Stale"),),
            (dict(entrance(), ward_code="BAD"),),
        ]:
            with pytest.raises(ValueError):
                publish(*bad)
            assert guides.coverage()["features"] == 2
        conn.execute("UPDATE company_locations SET name='Renamed' WHERE site_id='1'")
        assert guides.coverage()["features"] == 0
        assert guides.coverage(include_recovered=True)["features"] == 1
