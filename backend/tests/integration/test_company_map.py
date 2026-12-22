import gzip
import importlib.util
import json
from pathlib import Path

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


def test_map_extension_tier_e_lifecycle(db_url, tmp_path, monkeypatch):
    directory = tmp_path / "directory_ext.csv"
    directory.write_text(
        "site_id,ten,dia_chi,ma_so,loai_hinh,nganh\n"
        "1,Base B,Pho Mau 1,0000000001,cafe,food\n"
        "2,Ref R,Pho Mau 2,0000000002,cafe,food\n"
        "3,Ext Alias,Pho Mau 3,0000000003,office,tech\n"
        "4,Ext Range,Pho Mau 4,0000000004,cafe,food\n"
        "5,Ext Interp,Pho Mau 5,0000000005,cafe,food\n"
        "6,Dup Verified,Pho Mau 6,0000000006,cafe,food\n"
        "7,Verified Target,Pho Mau 6,0000000006,cafe,food\n",
        "utf8",
    )
    base_path = tmp_path / "base_map.jsonl.gz"
    ext_path = tmp_path / "ext_map.jsonl.gz"

    dir_rows = records(directory)
    base_items = [
        dict(
            site_id="1",
            ten="Base B",
            dia_chi="Pho Mau 1",
            ma_so="0000000001",
            location=dict(
                ward_code="TEST-A",
                tier="B",
                method="house_number",
                osm_ids=["node/1"],
                attribution="OSM",
                reason="thieu_tuyen",
                label="Base B",
                wkt="POINT (105.782 21.022)",
            ),
        ),
        dict(
            site_id="2",
            ten="Ref R",
            dia_chi="Pho Mau 2",
            ma_so="0000000002",
            location=dict(
                ward_code="TEST-A",
                tier="R",
                method="street",
                osm_ids=["way/2"],
                attribution="OSM",
                reason="tham_khao_tuyen",
                label="Ref R",
                wkt="LINESTRING (105.784 21.025,105.786 21.025)",
            ),
        ),
    ]

    def ext_entry(site_id, ten, dia_chi, ma_so, **loc_overrides):
        loc = dict(
            ward_code="TEST-A",
            tier="E",
            method="building_alias",
            osm_ids=["way/10"],
            attribution="OSM",
            reason="khop_bi_danh_toa_nha",
            label=ten,
            wkt="POINT (105.783 21.023)",
            distance_m=15,
            span_m=None,
            street_id=100,
        )
        loc.update(loc_overrides)
        return dict(site_id=site_id, ten=ten, dia_chi=dia_chi, ma_so=ma_so, location=loc)

    ext_items = [
        ext_entry("1", "Base B", "Pho Mau 1", "0000000001", osm_ids=["way/10"], wkt="POINT (105.783 21.023)"),
        ext_entry(
            "2",
            "Ref R",
            "Pho Mau 2",
            "0000000002",
            method="address_range",
            osm_ids=["node/20"],
            wkt="POINT (105.785 21.025)",
            distance_m=0,
            street_id=200,
        ),
        ext_entry(
            "3",
            "Ext Alias",
            "Pho Mau 3",
            "0000000003",
            osm_ids=["way/30"],
            wkt="POINT (105.786 21.026)",
            street_id=300,
        ),
        ext_entry(
            "4",
            "Ext Range",
            "Pho Mau 4",
            "0000000004",
            method="address_range",
            osm_ids=["node/40"],
            wkt="POINT (105.785 21.025)",
            distance_m=0,
            street_id=400,
        ),
        ext_entry(
            "5",
            "Ext Interp",
            "Pho Mau 5",
            "0000000005",
            method="extended_interpolation",
            osm_ids=["node/50", "node/51"],
            wkt="POINT (105.787 21.027)",
            distance_m=60,
            span_m=220,
            street_id=500,
        ),
        ext_entry(
            "6",
            "Dup Verified",
            "Pho Mau 6",
            "0000000006",
            osm_ids=["node/60"],
            wkt="POINT (105.788 21.028)",
            distance_m=5,
            street_id=600,
        ),
    ]

    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):

        def query(sql, values):
            with conn.cursor(row_factory=dict_row) as cur:
                return cur.execute(sql, values).fetchone()

        monkeypatch.setattr(layers, "query_one", query)
        monkeypatch.setattr(companies, "query_one", query)
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code IN ('TEST-A','TEST-B')")
        import_sites(conn, dir_rows)

        def write_and_load(path, batch, *, extension=False):
            with gzip.open(path, "wt", encoding="utf8") as out:
                for entry in batch:
                    print(json.dumps(entry), file=out)
            return load(conn, path, extension=extension)

        def page(**kwargs):
            return company_map(limit=500, offset=0, **kwargs)

        assert write_and_load(base_path, base_items) == {"B": 1, "R": 1}
        assert write_and_load(ext_path, ext_items, extension=True) == {"E": 6}

        # Invalid extension batches fail cleanly without mutating existing rows
        with pytest.raises(ValueError):
            write_and_load(ext_path, [base_items[0]], extension=True)
        with pytest.raises(ValueError):
            write_and_load(ext_path, [dict(ext_items[2], location=None)], extension=True)
        with pytest.raises(ValueError, match="Stale"):
            write_and_load(ext_path, [dict(ext_items[2], ma_so="0000000099")], extension=True)
        with pytest.raises(ValueError, match="outside"):
            write_and_load(
                ext_path,
                [ext_entry("3", "Ext Alias", "Pho Mau 3", "0000000003", wkt="POINT (105.795 21.025)")],
                extension=True,
            )
        with pytest.raises(ValueError):
            write_and_load(
                ext_path,
                [ext_entry("3", "Ext Alias", "Pho Mau 3", "0000000003", distance_m=61)],
                extension=True,
            )
        assert conn.execute("SELECT count(*) FROM company_map_extension").fetchone() == (6,)
        assert conn.execute("SELECT count(*) FROM company_map_evidence").fetchone() == (2,)
        assert conn.execute("SELECT count(*) FROM company_locations WHERE geom IS NOT NULL").fetchone() == (
            0,
        )

        # Default excludes E; reference layer R still works when E is not selected
        assert page()["total"] == 1
        r_only = page(tier=["R"])
        assert r_only["total"] == 1 and r_only["features"][0]["properties"]["site_id"] == "2"

        # Selecting E hides B-covered site 1, overrides R on site 2, never auto-verifies
        e_only = page(tier=["E"])
        assert e_only["total"] == 5
        assert {f["properties"]["site_id"] for f in e_only["features"]} == {"2", "3", "4", "5", "6"}
        assert all(f["properties"]["verified"] is False for f in e_only["features"])

        e_and_r = page(tier=["E", "R"])
        assert e_and_r["total"] == 5
        assert all(f["properties"]["tier"] == "E" for f in e_and_r["features"])

        # Filters work on tier E
        assert page(tier=["E"], kind="office", industry="tech")["total"] == 1
        assert page(tier=["E"], q="0000000005")["total"] == 1
        assert page(tier=["E"], ward="TEST-A")["total"] == 5
        assert page(tier=["E"], ward="TEST-B")["total"] == 0
        assert page(tier=["E"], bbox="105.7865,21.0265,105.7875,21.0275")["total"] == 1

        # Coverage backward compatibility vs include_extended=True
        legacy = companies.map_coverage()["summary"]
        assert "E" not in legacy["tiers"]
        assert legacy["sites"] == 2
        assert legacy["tiers"]["B"] == 1 and legacy["tiers"]["R"] == 1
        assert legacy["default_sites"] == legacy["default_positions"] == 1
        assert legacy["address_sites"] == legacy["address_positions"] == 1
        assert legacy["reference_sites"] == 1

        extended_cov = companies.map_coverage(include_extended=True)
        ext_summary = extended_cov["summary"]
        assert ext_summary["sites"] == sum(ext_summary["tiers"].values()) == 6
        assert ext_summary["sites"] == sum(row["sites"] for row in extended_cov["by_ward"])
        assert ext_summary["tiers"]["B"] == 1
        assert ext_summary["tiers"]["E"] == 5
        assert ext_summary["tiers"]["R"] == 0
        assert ext_summary["default_sites"] == ext_summary["default_positions"] == 1
        assert ext_summary["address_sites"] == 6
        assert ext_summary["address_positions"] == 5  # sites 2 and 4 share POINT(105.785 21.025)
        assert ext_summary["reference_sites"] == 0

        # Verified site hides duplicate pending site 6; rejected site 4 hidden; identity change deletes E
        conn.execute("""UPDATE company_locations SET review='verified',ward_code='TEST-A',evidence='checked',
                        geom=ST_SetSRID(ST_Point(105.789,21.029),4326) WHERE site_id='7'""")
        assert page(tier=["E"])["total"] == 4
        after_v = companies.map_coverage(include_extended=True)["summary"]["tiers"]
        assert after_v["V"] == 1 and after_v["B"] == 1 and after_v["E"] == 4 and after_v["R"] == 0

        conn.execute("UPDATE company_locations SET review='rejected' WHERE site_id='4'")
        assert page(tier=["E"])["total"] == 3

        conn.execute("UPDATE company_locations SET name='Renamed' WHERE site_id='5'")
        assert conn.execute("SELECT count(*) FROM company_map_extension WHERE site_id='5'").fetchone() == (0,)
        assert page(tier=["E"])["total"] == 2

        # Atomic full replace of E leaves base evidence intact and restores R on site 2
        assert write_and_load(ext_path, [ext_items[2]], extension=True) == {"E": 1}
        assert conn.execute("SELECT site_id FROM company_map_extension").fetchall() == [("3",)]
        assert conn.execute("SELECT count(*) FROM company_map_evidence").fetchone() == (2,)
        assert page(tier=["E", "R"])["total"] == 2


def test_map_extension_alley_methods_and_migration_0010(db_url, tmp_path, monkeypatch):
    directory = tmp_path / "directory_alley.csv"
    directory.write_text(
        "site_id,ten,dia_chi,ma_so,loai_hinh,nganh\n"
        "1,Base B,Pho Mau 1,0000000001,cafe,food\n"
        "2,Alley Num,Ngo 10 Pho Mau,0000000002,cafe,food\n"
        "3,Alley Interp,Ngo 12 Pho Mau,0000000003,office,tech\n"
        "4,Alley Mouth,Ngo 14 Pho Mau,0000000004,cafe,food\n"
        "5,Legacy Alias,Pho Mau 5,0000000005,cafe,food\n",
        "utf8",
    )
    base_path = tmp_path / "base_alley.jsonl.gz"
    ext_path = tmp_path / "ext_alley.jsonl.gz"
    dir_rows = records(directory)
    base_items = [
        dict(
            site_id="1",
            ten="Base B",
            dia_chi="Pho Mau 1",
            ma_so="0000000001",
            location=dict(
                ward_code="TEST-A",
                tier="B",
                method="house_number",
                osm_ids=["node/1"],
                attribution="OSM",
                reason="thieu_tuyen",
                label="Base B",
                wkt="POINT (105.782 21.022)",
            ),
        ),
        dict(
            site_id="2",
            ten="Alley Num",
            dia_chi="Ngo 10 Pho Mau",
            ma_so="0000000002",
            location=dict(
                ward_code="TEST-A",
                tier="R",
                method="alley",
                osm_ids=["way/201"],
                attribution="OSM",
                reason="tham_khao_tuyen",
                label="Alley Num",
                wkt="LINESTRING (105.784 21.025,105.786 21.025)",
            ),
        ),
    ]

    def ext_entry(site_id, ten, dia_chi, ma_so, **loc_overrides):
        loc = dict(
            ward_code="TEST-A",
            tier="E",
            method="alley_number",
            osm_ids=["node/21"],
            attribution="OSM",
            reason="so_nha_ngo_da_chuan_hoa",
            label=ten,
            wkt="POINT (105.785 21.025)",
            distance_m=0,
            span_m=None,
            street_id=201,
            historic_id=301,
        )
        loc.update(loc_overrides)
        return dict(site_id=site_id, ten=ten, dia_chi=dia_chi, ma_so=ma_so, location=loc)

    ext_items = [
        ext_entry("2", "Alley Num", "Ngo 10 Pho Mau", "0000000002"),
        ext_entry(
            "3",
            "Alley Interp",
            "Ngo 12 Pho Mau",
            "0000000003",
            method="alley_interpolation",
            osm_ids=["node/31", "node/32"],
            reason="noi_suy_doc_ngo",
            wkt="POINT (105.786 21.026)",
            distance_m=15,
            span_m=150,
            street_id=202,
            historic_id=302,
        ),
        ext_entry(
            "4",
            "Alley Mouth",
            "Ngo 14 Pho Mau",
            "0000000004",
            method="alley_mouth_estimate",
            osm_ids=["way/41", "node/42"],
            reason="noi_suy_dau_ngo",
            wkt="POINT (105.787 21.027)",
            distance_m=25,
            span_m=100,
            street_id=203,
            historic_id=303,
        ),
        ext_entry(
            "5",
            "Legacy Alias",
            "Pho Mau 5",
            "0000000005",
            method="building_alias",
            osm_ids=["way/51"],
            reason="khop_bi_danh_toa_nha",
            wkt="POINT (105.788 21.028)",
            distance_m=50,
            span_m=None,
            street_id=204,
            historic_id=None,
        ),
    ]

    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):

        def query(sql, values):
            with conn.cursor(row_factory=dict_row) as cur:
                return cur.execute(sql, values).fetchone()

        def constraint_names():
            rows = conn.execute(
                "SELECT conname FROM pg_constraint WHERE conrelid = 'company_map_extension'::regclass AND contype = 'c'"
            ).fetchall()
            return {row[0] for row in rows}

        def write_and_load(path, batch, *, extension=False):
            with gzip.open(path, "wt", encoding="utf8") as out:
                for entry in batch:
                    print(json.dumps(entry), file=out)
            return load(conn, path, extension=extension)

        def page(**kwargs):
            return company_map(limit=500, offset=0, **kwargs)

        names = constraint_names()
        assert {"company_map_extension_method_allowed", "company_map_extension_method_evidence"} <= names
        assert {"company_map_extension_method_check", "company_map_extension_check"}.isdisjoint(names)

        monkeypatch.setattr(layers, "query_one", query)
        monkeypatch.setattr(companies, "query_one", query)
        conn.execute("UPDATE admin_units SET parent_code='01' WHERE geo_code='TEST-A'")
        import_sites(conn, dir_rows)

        assert write_and_load(base_path, base_items) == {"B": 1, "R": 1}
        assert write_and_load(ext_path, ext_items, extension=True) == {"E": 4}

        # Default layer hides E; reference layer R remains available without E
        default_page = page()
        assert default_page["total"] == 1
        assert default_page["features"][0]["properties"]["site_id"] == "1"
        assert default_page["features"][0]["properties"]["tier"] == "B"
        r_only = page(tier=["R"])
        assert r_only["total"] == 1 and r_only["features"][0]["properties"]["site_id"] == "2"

        # Tier E returns all 4 extension rows unverified with exact evidence fields
        e_only = page(tier=["E"])
        assert e_only["total"] == 4
        by_site = {f["properties"]["site_id"]: f["properties"] for f in e_only["features"]}
        assert set(by_site) == {"2", "3", "4", "5"}
        assert all(p["verified"] is False and p["tier"] == "E" for p in by_site.values())
        assert by_site["2"]["method"] == "alley_number"
        assert by_site["2"]["osm_ids"] == ["node/21"]
        assert by_site["2"]["distance_m"] == 0 and by_site["2"]["span_m"] is None
        assert by_site["2"]["street_id"] == 201 and by_site["2"]["historic_id"] == 301
        assert by_site["3"]["method"] == "alley_interpolation"
        assert by_site["3"]["osm_ids"] == ["node/31", "node/32"]
        assert by_site["3"]["distance_m"] == 15 and by_site["3"]["span_m"] == 150
        assert by_site["3"]["street_id"] == 202 and by_site["3"]["historic_id"] == 302
        assert by_site["4"]["method"] == "alley_mouth_estimate"
        assert by_site["4"]["osm_ids"] == ["way/41", "node/42"]
        assert by_site["4"]["distance_m"] == 25 and by_site["4"]["span_m"] == 100
        assert by_site["4"]["street_id"] == 203 and by_site["4"]["historic_id"] == 303
        assert by_site["5"]["method"] == "building_alias"
        assert by_site["5"]["osm_ids"] == ["way/51"]
        assert by_site["5"]["distance_m"] == 50 and by_site["5"]["span_m"] is None
        assert by_site["5"]["street_id"] == 204 and by_site["5"]["historic_id"] is None
        assert conn.execute(
            "SELECT count(*) FROM company_locations WHERE geom IS NOT NULL AND site_id IN ('1','2','3','4','5')"
        ).fetchone() == (0,)

        # E overrides R on site 2 without duplicates
        e_and_r = page(tier=["E", "R"])
        assert e_and_r["total"] == 4
        assert all(f["properties"]["tier"] == "E" for f in e_and_r["features"])

        # Coverage default excludes E; include_extended includes all 4 E rows
        legacy = companies.map_coverage()["summary"]
        assert "E" not in legacy["tiers"]
        assert legacy["sites"] == 2 and legacy["tiers"]["B"] == 1 and legacy["tiers"]["R"] == 1
        ext_cov = companies.map_coverage(include_extended=True)["summary"]
        assert ext_cov["tiers"]["E"] == 4 and ext_cov["tiers"]["B"] == 1 and ext_cov["tiers"]["R"] == 0
        assert ext_cov["default_sites"] == 1 and ext_cov["address_sites"] == 5
        assert ext_cov["reference_sites"] == 0

        # Invalid alley batches are rejected without modifying stored rows
        for invalid in (
            ext_entry("2", "Alley Num", "Ngo 10 Pho Mau", "0000000002", distance_m=26),
            ext_entry("2", "Alley Num", "Ngo 10 Pho Mau", "0000000002", historic_id=None),
            ext_entry(
                "4",
                "Alley Mouth",
                "Ngo 14 Pho Mau",
                "0000000004",
                method="alley_mouth_estimate",
                osm_ids=["node/1", "node/2"],
                span_m=20,
            ),
            ext_entry(
                "3",
                "Alley Interp",
                "Ngo 12 Pho Mau",
                "0000000003",
                method="alley_interpolation",
                osm_ids=["node/31", "node/32"],
                span_m=151,
            ),
            ext_entry(
                "4",
                "Alley Mouth",
                "Ngo 14 Pho Mau",
                "0000000004",
                method="alley_mouth_estimate",
                osm_ids=["way/41", "node/42"],
                span_m=101,
            ),
        ):
            with pytest.raises(ValueError):
                write_and_load(ext_path, [invalid], extension=True)
        assert conn.execute("SELECT count(*) FROM company_map_extension").fetchone() == (4,)

        # Database CHECK constraints enforce alley invariants independently of the pipeline
        insert_sql = """INSERT INTO company_map_extension(
            site_id,tier,method,label,reason,attribution,osm_ids,ward_code,geom,
            distance_m,span_m,historic_id,street_id
        ) VALUES (
            '1','E',%s,'Bad','reason','OSM',%s,'TEST-A',
            ST_SetSRID(ST_Point(105.785,21.025),4326),%s,%s,%s,201
        )"""
        for params in (
            ("alley_number", ["node/1"], 10, None, None),
            ("alley_number", ["node/0"], 10, None, 301),
            ("alley_mouth_estimate", ["way/1", None], 10, 20, 301),
            ("alley_interpolation", ["node/1", "bogus"], 10, 20, 301),
            ("alley_number", ["node/1"], 26, None, 301),
            ("alley_interpolation", ["node/1", "node/2"], 10, 151, 301),
            ("alley_mouth_estimate", ["node/1", "node/2"], 10, 20, 301),
            ("alley_mouth_estimate", ["way/1", "node/2"], 10, 101, 301),
        ):
            with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
                conn.execute(insert_sql, params)

        # Migration 0010 downgrade drops only alley methods, keeps legacy E, and restores 0009 checks
        migration_path = (
            Path(__file__).resolve().parents[2]
            / "alembic"
            / "versions"
            / "0010_company_map_extension_alley.py"
        )
        spec = importlib.util.spec_from_file_location("migration_0010", migration_path)
        assert spec is not None and spec.loader is not None
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)

        for statement in migration.DOWNGRADE:
            conn.execute(statement)
        assert conn.execute("SELECT site_id FROM company_map_extension").fetchall() == [("5",)]
        down_names = constraint_names()
        assert {"company_map_extension_method_check", "company_map_extension_check"} <= down_names
        assert {"company_map_extension_method_allowed", "company_map_extension_method_evidence"}.isdisjoint(
            down_names
        )
        with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
            conn.execute(insert_sql, ("alley_number", ["node/1"], 10, None, 301))

        # Re-applying 0010 upgrade restores named constraints, preserves site 5, and accepts alley rows
        for statement in migration.UPGRADE:
            conn.execute(statement)
        up_names = constraint_names()
        assert {"company_map_extension_method_allowed", "company_map_extension_method_evidence"} <= up_names
        assert {"company_map_extension_method_check", "company_map_extension_check"}.isdisjoint(up_names)
        assert conn.execute("SELECT site_id FROM company_map_extension").fetchall() == [("5",)]
        assert write_and_load(ext_path, ext_items, extension=True) == {"E": 4}


def test_routes(client):
    url = "/api/v1/companies/map"
    assert client.get(url + "?tier=A&tier=B").status_code == 200
    assert client.get(url + "?tier=E").status_code == 200
    assert client.get(url + "?tier=X").status_code == 422
    empty = client.get(url + "/coverage?q=no-such-company").json()
    assert empty["summary"]["sites"] == 0 and empty["by_ward"] == []
    assert "E" not in empty["summary"]["tiers"]
    extended = client.get(url + "/coverage?q=no-such-company&include_extended=true").json()
    assert extended["summary"]["sites"] == 0 and extended["summary"]["tiers"]["E"] == 0
    default_false = client.get(url + "/coverage?q=no-such-company&include_extended=false").json()
    assert "E" not in default_false["summary"]["tiers"]
    assert client.get(url + "/coverage?bbox=bad").status_code == 400
    assert client.get(url + "?bbox=oops").status_code == 400
    assert client.get(url + "?limit=2001").status_code == 422
