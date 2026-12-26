"""Run against the installed offline snapshot without opening PostGIS or the SDK."""

import logging

from fastapi.testclient import TestClient

from app.main import app


def main():
    logging.getLogger("httpx").setLevel(logging.WARNING)
    api = TestClient(app)
    path = "/api/v1/expansion"
    data = api.get(path + "/summary").raise_for_status().json()["outlets"]
    assert data["inputs"] == data["merged"] + data["total"]
    assert sum(data["sectors"].values()) == data["total"]
    assert len(data["wards"]) == 126
    for v in data["views"]:
        q = {"layer": v["key"], "bbox": "105,20,107,22"}
        result = api.get(path, params=q).raise_for_status().json()
        assert len(result["items"]) + sum(c["count"] for c in result["clusters"]) == v["points"]
        assert len(result["clusters"]) <= 252
        if v["key"] == "outlets":
            assert result["positions"] == data["positions"]
    for w in data["wards"]:
        result = (
            api.get(path, params={"layer": "outlets", "ward": w["code"], "limit": 1})
            .raise_for_status()
            .json()
        )
        assert result["total"] == w["food"] + w["retail"] + w["business"]
    print("Checked 126 wards and 4 clustered layers", data["total"], data["positions"])


if __name__ == "__main__":
    main()
