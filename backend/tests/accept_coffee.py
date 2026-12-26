"""Verify the installed coffee release over HTTP without launching any provider."""

from fastapi.testclient import TestClient

from app.main import app


def main():
    api = TestClient(app)
    root = "/api/v1/coffee"
    data = api.get(root).raise_for_status().json()
    s = data["summary"]
    assert s["total"] + s["merged"] == s["osm"] + s["raw"]
    assert len(data["wards"]) == 126 and sum(w["count"] for w in data["wards"]) == s["total"]
    assert sum(w["uncertain"] for w in data["wards"]) == s["uncertain"]
    research = data["research"]
    chains = research["chains"]["rows"]
    assert len(chains) == 4 and len({r["brand"] for r in chains}) == 4
    for r in chains:
        assert 0 < r["top"] <= r["eligible"] <= 126
        assert all(0 <= r[k] <= r["sample"] for k in ("density", "model", "supply"))
    for group in research["scenarios"]["groups"].values():
        for items in group.values():
            assert len(items) == len({a["code"] for a in items})
            for a in items:
                assert len(a["ranks"]) == 3 and all(1 <= i <= len(items) for i in a["ranks"])
                assert all(0 <= i <= 100 for i in a["scores"])
    assert len(api.get(root + "/00166").json()["segments"]) == 3
    assert api.get(root + "/11111").status_code == 404
    grid = api.get(root + "/grid").json()
    assert len(grid["cells"]) == 82
    assert api.get(root + "/grid?max_cafes=-1").status_code == 422
    assert api.get(root + "/report.pdf").content.startswith(b"%PDF")
    print(s, grid["holdout"], data["comparison"])


if __name__ == "__main__":
    main()
