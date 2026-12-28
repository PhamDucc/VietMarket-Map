"""Rollback every change after testing incremental imports on the dedicated test DB."""

import datetime

import psycopg
import pytest
from shapely.geometry import MultiPolygon, box

from pipelines.load import common, osm, population

pytestmark = pytest.mark.db


def test_incremental_batches_keep_area_population_and_review(db_url):
    with psycopg.connect(db_url) as conn, conn.transaction(force_rollback=True):
        common.ensure_sources(conn, ["osm_boundaries", "osm_pois", "pop_manual"])
        for code, x in [("A", 105), ("B", 106), ("A", 105)]:
            osm.load_boundaries(
                conn, [{"geo_code": code, "name": code, "geom": MultiPolygon([box(x, 20, x + 0.1, 20.1)])}]
            )
            osm.load_pois(conn, {f"node/{code}": (code, "cafe", x, 20)})
            if (
                code == "A"
                and not conn.execute("SELECT 1 FROM indicator_values WHERE geo_code='A'").fetchone()
            ):
                population.upsert_manual(
                    conn, [{"geo_code": "A", "population": 42, "period": "2025"}], "observed"
                )
                conn.execute("UPDATE pois SET verified=true,name='reviewed' WHERE osm_id='node/A'")
        assert conn.execute("SELECT count(*) FROM admin_units WHERE geo_code IN ('A','B')").fetchone()[0] == 2
        assert conn.execute("SELECT count(*) FROM pois WHERE source_id='osm_pois'").fetchone()[0] == 2
        assert conn.execute("SELECT name,verified FROM pois WHERE osm_id='node/A'").fetchone() == (
            "reviewed",
            True,
        )
        assert conn.execute("SELECT value FROM indicator_values WHERE geo_code='A'").fetchone()[0] == 42
        taken = datetime.date(2026, 12, 18)
        osm.load_pois(conn, {"node/B": ("B", "cafe", 106, 20)}, taken)
        dates = dict(
            conn.execute("SELECT osm_id,observed_at FROM pois WHERE source_id='osm_pois'").fetchall()
        )
        assert dates["node/B"] == taken and dates["node/A"] != taken
        with pytest.raises(ValueError), conn.transaction():
            osm.load_pois(conn, {"node/C": ("C", "cafe", 105, 20)})
            osm.load_boundaries(conn, [])
        assert not conn.execute("SELECT 1 FROM pois WHERE osm_id='node/C'").fetchone()
