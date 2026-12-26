import json
import sqlite3
from contextlib import closing

from fastapi.testclient import TestClient

from app.api.v1.endpoints import expansion
from app.main import app
from pipelines.company_coverage import SCHEMA
from pipelines.location_duplicates import representatives, siblings
from pipelines.location_match import Site


def test_repeat_filings_keep_at_most_one():
    sites = {s: Site(s, "Tên ABC", "123 Đường Huế", "1234" if s == "2" else "") for s in ["1", "2", "3"]}
    grouped = siblings(sites)
    assert representatives(sites, set(), grouped) == {"2"}
    assert not representatives(sites, {"1"}, grouped)
    sites["3"] = Site("3", "Tên ABC", "123 Đường Huế", "5678")
    assert not representatives(sites, set(), siblings(sites))


def test_snapshot_counts_are_exclusive(tmp_path, monkeypatch):
    path = tmp_path / "local.sqlite"
    monkeypatch.setattr(expansion, "COVERAGE_INDEX", path)
    api = TestClient(app)
    endpoint = "/api/v1/expansion"
    assert api.get(endpoint, params={"layer": "coverage"}).status_code == 503
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO stats VALUES(?)", (json.dumps({"version": 1}),))
        db.executemany(
            "INSERT INTO records(layer,id,verified,method,lon,lat,search) VALUES (?,?,?,?,105.8,21.02,'ha noi')",
            [
                ("base", "A", 1, "V"),
                ("base", "B", 0, "T"),
                ("additional", "C", 0, "address"),
                ("refinement", "B", 0, "address"),
            ],
        )
        db.commit()
    data = api.get(endpoint, params={"layer": "coverage", "q": "Hà Nội"}).json()
    assert data["total"] == 3
    assert {i["site_id"] for i in data["items"]} == {"A", "B", "C"}
    assert [i["site_id"] for i in data["items"] if i["verified"]] == ["A"]
    for key in ("refinement", "additional"):
        assert api.get(endpoint, params={"layer": key}).json()["total"] == 1
    assert api.get(endpoint, params={"layer": "coverage", "bbox": "105,21,105,22"}).status_code == 422
