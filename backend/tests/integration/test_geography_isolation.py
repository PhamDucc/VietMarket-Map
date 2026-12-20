import json

import psycopg
import pytest
from psycopg.rows import dict_row

from app.api.v1.endpoints import locations
from app.repositories import stats
from pipelines.load.osm import load_boundaries

pytestmark = pytest.mark.db


def test_demo_fallback_and_boundary_isolation(db_url, monkeypatch):
    with psycopg.connect(db_url, row_factory=dict_row) as conn, conn.transaction(force_rollback=True):
        monkeypatch.setattr(stats, "query_one", lambda sql, args: conn.execute(sql, args).fetchone())
        monkeypatch.setattr(locations, "query", lambda sql, args: conn.execute(sql, args).fetchall())
        monkeypatch.setattr(locations, "count_in_polygon", lambda g: {"counts": {}})
        g = json.dumps(
            {
                "type": "Polygon",
                "coordinates": [
                    [
                        [105.784, 21.024],
                        [105.786, 21.024],
                        [105.786, 21.026],
                        [105.784, 21.026],
                        [105.784, 21.024],
                    ]
                ],
            }
        )
        ref = stats.population_in_polygon(g)
        assert ref and ref["pop_est"] > 0
        conn.execute("UPDATE admin_units SET level='demo' WHERE level='xa_phuong'")
        assert stats.population_in_polygon(g) == ref
        assert len(locations.analyze(locations.Location(lng=105.785, lat=21.025))["rings"]) == 2
        conn.execute(
            "UPDATE admin_units SET level='xa_phuong',geography_version='VN-2025' WHERE geo_code='TEST-B'"
        )
        assert stats.population_in_polygon(g) is None
        with pytest.raises(ValueError, match="separate database"):
            load_boundaries(conn, [{"geo_code": "OTHER"}])
