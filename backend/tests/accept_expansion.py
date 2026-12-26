"""Offline acceptance on the two Hanoi batches. No database service or API key required."""

import json
import sqlite3
from collections import Counter
from contextlib import closing

from fastapi.testclient import TestClient

from app.main import app
from app.services.expansion import INDEX


def main() -> None:
    api = TestClient(app)
    base = "/api/v1/expansion"
    stats = api.get(base + "/summary").raise_for_status().json()
    assert stats["available"]
    assert (stats["total"], stats["points"], len(stats["wards"])) == (115448, 105995, 126)
    assert len(stats["layers"]) == 12
    assert len(stats["reviews"]) == 22 and len({r["site_id"] for r in stats["reviews"]}) == 21
    for item in stats["layers"]:
        key = item["key"]
        result = api.get(base, params={"layer": key}).raise_for_status().json()
        assert result["total"] == item["total"] and result["points"] == item["points"]
        assert all(not r["verified"] for r in result["items"])
        if item["points"]:
            mapped = api.get(base, params={"layer": key, "bbox": "105,20,107,22"}).raise_for_status().json()
            assert len(mapped["items"]) + sum(x["count"] for x in mapped["clusters"]) == item["points"]
    with closing(sqlite3.connect(INDEX.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert not db.execute(
            "SELECT count(*) FROM records WHERE verified OR (lon IS NULL)!=(lat IS NULL)"
        ).fetchone()[0]
        assert not db.execute(
            "SELECT count(*) FROM records WHERE layer IN ('sale','rent') AND lon IS NULL AND (ward!='' OR ward_name!='')"
        ).fetchone()[0]
        types = Counter(
            dict(
                db.execute("SELECT category, count(*) FROM records WHERE layer='business' GROUP BY category")
            )
        )
        assert types == {"company": 1741, "business_service": 11508}
        assert dict(db.execute("SELECT batch,count(*) FROM records GROUP BY batch")) == {1: 80416, 2: 35032}
    print(json.dumps({k: stats[k] for k in ("total", "points", "batches")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
