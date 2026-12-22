"""All provider traffic is injected. A real HTTP request is a test failure."""

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.api.v1.endpoints import wemap as api
from app.services.market_gaps import analyze_market_gaps
from app.services.menu import prices
from app.services.wemap import Budget, Gateway
from app.services.wemap_route import decode
from app.services.wemap_transport import Transport

TRIP = {"origin": [105.8, 21.03], "destination": [105.801, 21.031], "request_wemap": True}
HIT = {"display_name": "12 Phố Huế, Hà Nội", "lon": "105.8", "lat": "21.03"}
LINE = "olj_C_awdSgEgE"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(Transport, "__call__", lambda *args: pytest.fail("unexpected WeMap transport"))
    monkeypatch.setattr(api, "check_center", lambda *_: None)
    monkeypatch.setattr(api, "search_places", lambda *args: {"results": [{"id": "HN-4"}]})
    app = FastAPI()
    app.include_router(api.router)
    with TestClient(app) as c:
        yield c


def test_search_offline_identifiers_and_cache(client, monkeypatch):
    calls = []

    def send(op, params):
        calls.append((op, params))
        return [HIT, HIT, {"lon": True, "lat": 21}, dict(HIT, lon=106.8)]

    g = Gateway(Budget(1), send)
    monkeypatch.setattr(api, "gateway", lambda: g)
    assert client.get("/wemap/status").json()["provider_quota"] is None
    for q in ["HN-4", "0123456789", "00166"]:
        assert (
            client.post("/wemap/search", json={"q": q, "request_wemap": True}).json()["reason"]
            == "local_identifier"
        )
    assert client.post("/wemap/search", json={"q": "Phố Huế"}).json()["preferred"] == "local"
    assert not calls
    for text in ["Phố Huế", " Phố   Huế "]:
        out = client.post("/wemap/search", json={"q": text, "request_wemap": True}).json()
        assert out["preferred"] == "wemap" and len(out["wemap"]) == 1
        assert out["wemap"][0]["lng"] == 105.8 and out["local"]
    assert len(calls) == 1
    assert g.search("Quận khác") == ([], "quota_exhausted")
    assert client.post("/wemap/search", json={"q": "abc", "request_wemap": "true"}).status_code == 422


def test_directions_and_location(client, monkeypatch):
    calls = []

    def send(op, params):
        calls.append((op, params))
        return {"paths": [{"time": 90000, "distance": 162, "points": LINE}]}

    g = Gateway(Budget(1), send)
    monkeypatch.setattr(api, "gateway", lambda: g)
    monkeypatch.setattr(api, "analyze", lambda loc: {"rings": []})
    data = client.post("/wemap/location", json={**TRIP, "target_minutes": 1, "mode": "motorbike"}).json()
    assert not data["within_target"] and data["trip"]["duration_s"] == 90
    assert data["trip"]["geometry"]["coordinates"] == [TRIP["origin"], TRIP["destination"]]
    assert calls[0][1]["profile"] == "motorcycle" and calls[0][1]["point"] == [
        "21.03,105.8",
        "21.031,105.801",
    ]
    assert client.post("/wemap/directions", json={**TRIP, "origin": [21, 105]}).status_code == 422


@pytest.mark.parametrize("line", ["", "?", "~~~~~~", LINE[:-1]])
def test_malformed_routes(line):
    with pytest.raises(ValueError):
        decode(line)


def test_fallback_sanitized(client, monkeypatch):
    def timeout(*_):
        raise TimeoutError("redacted-example")

    g = Gateway(Budget(2), timeout)
    monkeypatch.setattr(api, "gateway", lambda: g)
    monkeypatch.setattr(api.offline_route, "route", lambda *_: {"source": "osm_offline"})
    res = client.post("/wemap/directions", json=TRIP)
    assert res.json() == {"source": "osm_offline", "fallback_reason": "timeout"}
    assert "redacted-example" not in res.text

    def fail(*_):
        raise HTTPException(422, "outside")

    monkeypatch.setattr(api.offline_route, "route", fail)
    r = client.post("/wemap/directions", json=TRIP)
    assert r.status_code == 422 and r.json()["detail"]["fallback_reason"] == "cooldown_active"
    assert g.status()["used"] == 1


def test_company_never_promotes_candidate(client, monkeypatch):
    g = Gateway(Budget(1), lambda *_: [HIT])
    monkeypatch.setattr(api, "gateway", lambda: g)
    row = {"address": "12 Phố Huế", "tier": "A", "ward_code": "00166", "shadowed": False, "review": "pending"}
    monkeypatch.setattr(api, "query_one", lambda *_: row.copy())
    monkeypatch.setattr(
        api, "query", lambda sql, *_: [] if "address_candidates" in sql else [{"geo_code": "00166"}]
    )

    def validation():
        d = client.post("/wemap/company", json={"site_id": "HN-1", "request_wemap": True}).json()
        assert not d["local"]["verified"] and not d["candidates"][0]["verified"]
        return d["candidates"][0]["validation"]["review_status"]

    assert validation() == "priority_review"
    row["ward_code"] = None
    assert validation() == "manual_review"
    row["ward_code"] = "99999"
    assert validation() == "reject_candidate" and g.status()["used"] == 1


def test_supply_evidence_and_menu():
    base = dict(name="A", residents=2000, area_km2=3, total_pois=7)
    results = analyze_market_gaps(
        [dict(base, geo_code="00100", observed=0), dict(base, geo_code="00101", observed=3)]
    )["results"]
    assert results[0]["observed_rank"] is None and results[1]["observed_rank"] == 1
    assert all(r["within_budget"] == 0 for r in prices(0)["groups"])
    assert all(r["within_budget"] is None for r in prices()["groups"])


def test_poi_keeps_origins_and_limits_radius(monkeypatch, client):
    g = Gateway(Budget(1), lambda *_: [HIT, dict(HIT, lon=105.85)])
    monkeypatch.setattr(api, "gateway", lambda: g)
    monkeypatch.setattr(api, "query", lambda *_: [{"id": 1, "source_id": "osm_pois"}])
    monkeypatch.setattr(api, "query_one", lambda sql, p: {"meters": 5 if p[2] == 105.8 else 4500})
    r = client.post("/wemap/poi", json={"q": "Test", "center": TRIP["origin"], "request_wemap": True})
    result = r.json()
    assert result["preferred"] == "wemap" and result["local"][0]["id"] == 1
    assert len(result["wemap"]) == 1 and not result["wemap"][0]["verified"]


def test_explicit_request_with_disabled_gateway(client, monkeypatch):
    g = Gateway(Budget(0))
    monkeypatch.setattr(api, "gateway", lambda: g)
    assert (
        client.post("/wemap/search", json={"q": "name", "request_wemap": True}).json()["reason"] == "offline"
    )
    assert client.get("/wemap/status").json()["used"] == 0
    assert client.post("/wemap/search", json={"q": "name", "key": "ignored"}).status_code == 422


@pytest.mark.parametrize(
    "address",
    [
        "So 5 Ngo 9 Pho Lieu Giai, Ba Dinh, Ha Noi",
        "Ngõ 9, Số 5 Phố Liễu Giai, Hà Nội",
        "Tang 3, So 5 Ngo 9 Pho Lieu Giai",
    ],
)
def test_ascii_alley_and_explicit_house(address):
    item = api.validate_address("Số 5 Ngõ 9 Phố Liễu Giai, Hà Nội", {"address": address}, True)
    assert item["review_status"] == "priority_review"
    assert item["verified"] is False


def test_operator_guard(client, monkeypatch):
    from types import SimpleNamespace

    from pydantic import SecretStr

    config = SimpleNamespace(
        wemap_backend_enabled=True, wemap_operator_secret=SecretStr("synthetic-operator-for-unit-tests")
    )
    monkeypatch.setattr(api, "get_settings", lambda: config)
    monkeypatch.setattr(api, "gateway", lambda: Gateway(Budget(0)))
    req = {"q": "ABC", "request_wemap": True}
    assert client.post("/wemap/search", json=req).status_code == 403
    assert client.post("/wemap/search", json={"q": "ABC"}).status_code == 200
    assert (
        client.post(
            "/wemap/search",
            json=req,
            headers={"X-WeMap-Operator": config.wemap_operator_secret.get_secret_value()},
        ).status_code
        == 200
    )
