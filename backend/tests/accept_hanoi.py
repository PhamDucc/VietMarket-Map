"""Acceptance checks against the loaded Hanoi package. No seeding, mutations or SDK traffic."""

import json
from collections import Counter
from typing import Any

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from pipelines.spatial_audit import spatial_audit


def run(client: TestClient) -> dict[str, Any]:
    def call(path: str, body: dict[str, Any] | None = None, **params: Any) -> dict[str, Any]:
        url = "/api/v1/" + path
        response = client.get(url, params=params) if body is None else client.post(url, json=body)
        response.raise_for_status()
        return response.json()

    for level, expected in [("quoc_gia", 1), ("tinh", 34), ("xa_phuong", 126)]:
        shapes = call("regions", level=level)["features"]
        assert len(shapes) == expected and all(f["geometry"] for f in shapes), level
    city = call("regions/01/profile")
    wards = sum(f["properties"]["population"] for f in shapes)
    # Số cấp tỉnh của Cục Thống kê và tổng xã/phường theo đề án 2025 là hai nguồn khác nhau, lệch dưới 1%.
    allowed = 0.01 * wards if city["pop_source"] == "nso_province_2025" else 0
    assert city["population"] and abs(wards - city["population"]) <= allowed
    assert call("roads", ward="00166", limit=1)["features"]
    assert call("pois", ward="00166", limit=1)["features"]
    data = call("data/quality")
    check = spatial_audit()
    loaded = check["loaded"]
    assert loaded["wards"] == 126 and not loaded["invalid_shapes"] and not loaded["missing_population"]
    assert not check["address_conflicts"]
    summary = call("companies/map/coverage", include_extended=True)["summary"]
    assert summary["address_sites"] == loaded["address_sites"] == data["summary"]["address_sites"] > 0
    assert summary["address_positions"] == data["summary"]["positions"]
    assert call("companies/map", limit=1)["total"] == summary["default_sites"]
    examples = call("companies/communes")
    communes = examples["results"]
    assert len(communes) == 75 and all(len(w["examples"]) <= 5 for w in communes)
    sample = [s for w in communes for s in w["examples"]]
    assert all(s["point_tier"] is None for s in sample if s["basis"] != "address_point")
    sid = sample[0]["site_id"]
    assert call("companies/address-context", site_id=sid)["requires_confirmation"]
    assert call("search/places", kind="company", q=sid)["results"][0]["site_id"] == sid
    industries = call("companies/industries", limit=1)
    assert (
        sum(industries["summary"].values())
        == industries["missing"]
        == data["summary"]["active_missing_industry"]
    )
    result = call("market/insights", ward="00166")
    assert result["competition"]["comparison"]
    assert result["observations"]["named_cafes"] <= result["competition"]["observed_cafes"]
    assert result["demand_evidence"]["hypotheses"] and result["demand_evidence"]["measured_demand"] is None
    gaps = call("market/gaps", category="cafe")["results"]
    blank = next((r for r in gaps if not r["observed"]), None)
    if blank:
        no_cafes = call("market/insights", ward=blank["geo_code"])
        assert no_cafes["supply_status"] == "insufficient" and no_cafes["competition"]["comparison"] is None
    menu = call("market/prices", budget_vnd=35000)
    assert all(x["url"] for group in menu["groups"] for x in group["items"])
    top = call("market/recommendations", {"ward": "00166", "evidence_only": True})["results"][0]
    assert not top["flags"] and round(sum(f["points"] for f in top["evidence"]["factors"]), 4) == top["score"]
    assert len(call("scoring/rank", {"weights": {}})["results"]) == 126
    return {
        "population": city["population"],
        "layers": loaded,
        "companies": data["summary"],
        "communes_with_examples": examples["with_examples"],
        "communes_at_limit": examples["at_limit"],
        "sample": dict(Counter(s["basis"] for s in sample)),
        "industry": industries["summary"],
        "cafe_wards": sum(bool(r["observed"]) for r in gaps),
        "price_listings": menu["listings"],
        "top_evidence": top["evidence"]["status"],
        "outliers": {k: v for k, v in check.items() if k not in ("review", "loaded")},
    }


if __name__ == "__main__":
    if get_settings().wemap_backend_enabled or not __debug__:
        raise SystemExit("Disable live WeMap and run Python with assertions enabled")
    with TestClient(app) as client:
        print(json.dumps(run(client), ensure_ascii=False, indent=2))
