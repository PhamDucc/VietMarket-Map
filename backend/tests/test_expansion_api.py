import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints import expansion
from app.main import app
from pipelines.market_expansion import SCHEMA

BASE = "/api/v1/expansion"
client = TestClient(app)


def test_expansion_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "test.sqlite"
    monkeypatch.setattr(expansion, "INDEX", path)
    assert client.get(BASE + "/summary").json() == {"available": False}
    assert client.get(BASE).status_code == 503
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO stats VALUES (?)", (json.dumps({"total": 401}),))
        db.executemany(
            "INSERT INTO records (id,batch,layer,ward,lon,lat,score,search) VALUES (?,1,'business','00166',?,21.03,?,?)",
            [(str(i), 105.78 + i / 10000, 0.75 if i < 200 else 0.80, "cau giay") for i in range(400)],
        )
        db.execute("INSERT INTO records(id,layer) VALUES('x','sale')")
        db.commit()
    assert client.get(BASE + "/summary").json()["available"]
    assert client.get(BASE, params={"layer": "typo"}).status_code == 422
    assert client.get(BASE, params={"layer": "economy", "ward": "00166"}).status_code == 422
    assert client.get(BASE, params={"bbox": "4,5,2,1"}).status_code == 422
    page = client.get(
        BASE, params={"q": "Cầu Giấy", "min_score": 0.8, "ward": "00166", "offset": 10, "limit": 10}
    ).json()
    assert page["total"] == 200 and page["has_more"] and len(page["items"]) == 10
    assert not any(item["verified"] for item in page["items"])
    assert client.get(BASE, params={"layer": "sale"}).json()["points"] == 0
    assert client.get(BASE, params={"batch": 2}).json()["total"] == 0
    assert client.get(BASE, params={"q": "%"}).json()["total"] == 0
    mapped = client.get(BASE, params={"bbox": "105,20,106,22"}).json()
    assert sum(c["count"] for c in mapped["clusters"]) == 400 and not mapped["items"]
    with closing(sqlite3.connect(path)) as db:
        for source, observed, last in [
            ("Overture Maps (meta)", "2026-12-07", 100),
            ("Overture Maps (meta) · © OpenStreetMap contributors", "2025", 110),
            ("WeMap Search v2 · Data © OpenStreetMap contributors", "", 115),
        ]:
            db.execute(
                "UPDATE records SET source=?,observed=? WHERE source IS NULL AND CAST(id AS INT)<? AND layer='business'",
                (source, observed, last),
            )
        db.commit()
    facets = client.get(BASE + "/facets").json()
    assert {s["key"]: s["count"] for s in facets["sources"]} == {
        "overture": 110,
        "osm": 15,
        "wemap": 5,
        "other": 285,
    }
    assert [(y["key"], y["count"]) for y in facets["years"]] == [("2026", 100), ("2025", 10), ("none", 290)]
    chosen = client.get(BASE + "/facets", params={"source": "osm", "year": "2026"}).json()
    assert [(y["key"], y["count"]) for y in chosen["years"]] == [("2025", 10), ("none", 5)]
    assert [(s["key"], s["count"]) for s in chosen["sources"]] == [("overture", 100)]
    for query, total in [
        ({"source": "osm"}, 15),
        ({"source": "osm", "year": "2025"}, 10),
        ({"source": "other"}, 285),
        ({"year": "none"}, 290),
        ({"year": "2020"}, 0),
    ]:
        assert client.get(BASE, params=query).json()["total"] == total, query
    assert client.get(BASE, params={"source": "x"}).status_code == 422
    assert client.get(BASE, params={"year": "20"}).status_code == 422
    assert client.get(BASE + "/facets", params={"layer": "x"}).status_code == 422
    part = client.get(BASE, params={"bbox": "105.78,20,105.79001,22"}).json()
    assert len(part["items"]) == part["total"] == 101 and not part["clusters"]
