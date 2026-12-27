import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import start as service


def ward(i):
    return {
        "code": f"{i:05}",
        "name": f"Phường {i}",
        "area": 1,
        "population": 10000 * i,
        "office": i,
        "education": 10 - i,
        "transit": 0,
        "count": 5,
    }


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(service, "snapshot", lambda: {"wards": [ward(i) for i in range(1, 9)]})
    return TestClient(create_app())


def test_choice_leads_to_wards(client):
    r = client.get(
        "/api/v1/coffee/start", params={"group": "office", "budget": 30000, "ward": "00001"}
    ).json()
    assert r["persona"]["label"] == "Người làm văn phòng"
    assert [a["geo_code"] for a in r["areas"]["top"]] == ["00008", "00007", "00006", "00005", "00004"]
    assert r["areas"]["total"] == 8 and r["areas"]["asked"]["rank"] == 8
    assert all(a["best"] <= a["rank"] <= a["worst"] for a in r["areas"]["top"])
    assert r["menu"]["items"] and all(i["amount"] <= 30000 for i in r["menu"]["items"])
    # Phường hỏi đã nằm trong nhóm đầu thì không lặp lại
    top = client.get("/api/v1/coffee/start", params={"ward": "00008"}).json()
    assert top["areas"]["asked"] is None
    # Không nơi nào có điểm của nhóm khách này
    assert client.get("/api/v1/coffee/start", params={"group": "transit"}).json()["areas"]["top"] == []


def test_choice_works_without_the_coffee_package(client, monkeypatch):
    def missing():
        raise HTTPException(503, "thiếu")

    monkeypatch.setattr(service, "snapshot", missing)
    r = client.get("/api/v1/coffee/start", params={"budget": 15000}).json()
    assert r["areas"] is None and r["menu"]["items"] == [] and r["menu"]["lowest"] > 15000


@pytest.mark.parametrize("params", [{"group": "x"}, {"budget": 1}, {"budget": 200000}])
def test_choice_rejects_other_values(client, params):
    assert client.get("/api/v1/coffee/start", params=params).status_code == 422
