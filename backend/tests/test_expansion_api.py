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
    part = client.get(BASE, params={"bbox": "105.78,20,105.79001,22"}).json()
    assert len(part["items"]) == part["total"] == 101 and not part["clusters"]
