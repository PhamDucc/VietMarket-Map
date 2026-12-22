from typing import get_args

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints import market_gaps as endpoint
from app.repositories import pois as pois_repo
from app.services import market_gaps as svc


def make_ward(
    geo_code: str,
    name: str,
    residents: float | None,
    observed: int,
    total_pois: int,
    area_km2: float | None = 1.5,
) -> dict[str, object]:
    return {
        "geo_code": geo_code,
        "name": name,
        "residents": residents,
        "area_km2": area_km2,
        "observed": observed,
        "total_pois": total_pois,
    }


def test_categories_match_repositories_pois():
    assert set(pois_repo.CATEGORIES) <= set(svc.CATEGORIES)
    assert set(get_args(endpoint.Category)) == set(svc.CATEGORIES)


def test_analyze_market_gaps_basic_and_signed_gap():
    rows = [
        make_ward("00166", "Dich Vong", 20000.0, 2, 10, 2.0),
        make_ward("00167", "Yen Hoa", 30000.0, 18, 25, 3.0),
        make_ward("00168", "Mai Dich", 10000.0, 0, 5, 1.0),
    ]
    result = svc.analyze_market_gaps(rows, category="cafe")

    assert result["category"] == "cafe"
    assert result["geography_version"] == "VN-2025"
    assert result["parent_code"] == "01"
    assert result["population_source"] == "hn_plan"
    assert result["period"] == "2025"
    assert result["poi_source"] == "osm_pois"
    assert result["total_wards"] == 3
    assert result["eligible_wards"] == 3
    assert result["excluded_wards"] == 0

    benchmark = result["benchmark"]
    assert benchmark["total_residents"] == 60000.0
    assert benchmark["total_observed"] == 20
    assert benchmark["rate_per_resident"] == pytest.approx(20 / 60000.0)
    assert benchmark["rate_per_10k_residents"] == pytest.approx(10 / 3, abs=1e-4)
    assert benchmark["category_empty"] is False

    items = result["results"]
    assert [(r["geo_code"], r["rank"], r["eligible"]) for r in items] == [
        ("00166", 1, True),
        ("00168", 2, True),
        ("00167", 3, True),
    ]
    assert items[0]["expected"] == pytest.approx(6.6667, abs=1e-4)
    assert items[0]["gap"] == pytest.approx(4.6667, abs=1e-4)
    assert items[1]["observed"] == 0
    assert items[1]["expected"] == pytest.approx(3.3333, abs=1e-4)
    assert items[1]["gap"] == pytest.approx(3.3333, abs=1e-4)
    assert items[2]["expected"] == pytest.approx(10.0, abs=1e-4)
    assert items[2]["gap"] == pytest.approx(-8.0, abs=1e-4)
    assert sum(r["gap"] for r in items) == pytest.approx(0.0, abs=1e-3)
    assert "KHÔNG khẳng định nhu cầu thực" in result["note"]
    assert {s["source_id"] for s in result["sources"]} == {"hn_plan", "osm_pois"}


def test_excludes_missing_population_and_zero_total_pois_from_benchmark_and_rank():
    rows = [
        make_ward("00166", "Ward A", 10000.0, 2, 10),
        make_ward("00167", "Ward B", 10000.0, 6, 10),
        make_ward("00168", "No Pop", None, 50, 80),
        make_ward("00169", "Zero Pop", 0.0, 10, 20),
        make_ward("00170", "No POI", 50000.0, 0, 0),
    ]
    result = svc.analyze_market_gaps(rows, category="cafe")

    assert result["total_wards"] == 5
    assert result["eligible_wards"] == 2
    assert result["excluded_wards"] == 3
    assert result["benchmark"]["total_residents"] == 20000.0
    assert result["benchmark"]["total_observed"] == 8
    assert result["benchmark"]["benchmark_wards"] == 2

    by_code = {r["geo_code"]: r for r in result["results"]}
    assert by_code["00166"]["eligible"] is True and by_code["00166"]["rank"] == 1
    assert by_code["00166"]["expected"] == 4.0 and by_code["00166"]["gap"] == 2.0
    assert by_code["00167"]["eligible"] is True and by_code["00167"]["rank"] == 2
    assert by_code["00167"]["expected"] == 4.0 and by_code["00167"]["gap"] == -2.0

    for code, expected_missing in (
        ("00168", ["residents"]),
        ("00169", ["residents"]),
        ("00170", ["osm_pois"]),
    ):
        item = by_code[code]
        assert item["eligible"] is False
        assert item["expected"] is None
        assert item["gap"] is None
        assert item["rank"] is None
        assert item["missing"] == expected_missing
        assert item["warnings"]
    assert any("thiếu dân số" in w for w in result["warnings"])
    assert any("chưa có POI osm_pois" in w for w in result["warnings"])


def test_ties_competition_ranking_and_geo_code_order():
    rows = [
        # rate = 40 / 120 = 1/3 (non-terminating binary fraction)
        make_ward("00202", "Tie High B", 30.0, 9, 10),  # expected=10.0, gap=1.0
        make_ward("00201", "Tie High A", 60.0, 19, 20),  # expected=20.0, gap=1.0
        make_ward("00203", "Lower", 30.0, 12, 15),  # expected=10.0, gap=-2.0
        make_ward("00204", "Excluded", None, 1, 5),
    ]
    result = svc.analyze_market_gaps(rows, category="education")

    assert [(r["geo_code"], r["rank"], r["gap"]) for r in result["results"]] == [
        ("00201", 1, 1.0),
        ("00202", 1, 1.0),
        ("00203", 3, -2.0),
        ("00204", None, None),
    ]


def test_empty_category_skips_ranking():
    rows = [
        make_ward("00166", "Ward A", 10000.0, 0, 5),
        make_ward("00167", "Ward B", 20000.0, 0, 8),
        make_ward("00168", "No Pop With POI", None, 3, 4),
    ]
    result = svc.analyze_market_gaps(rows, category="office")

    assert result["eligible_wards"] == 0
    assert result["excluded_wards"] == 3
    assert result["benchmark"]["benchmark_wards"] == 2
    assert result["benchmark"]["total_observed"] == 0
    assert result["benchmark"]["category_empty"] is True
    assert result["benchmark"]["rate_per_resident"] is None
    assert result["benchmark"]["rate_per_10k_residents"] is None
    assert any("hoàn toàn rỗng" in w for w in result["warnings"])
    for item in result["results"]:
        assert item["eligible"] is False
        assert item["expected"] is None
        assert item["gap"] is None
        assert item["rank"] is None
        assert item["warnings"]


def test_ward_filter_after_calculation_and_missing_ward():
    rows = [
        make_ward("00166", "Ward A", 10000.0, 1, 10),
        make_ward("00167", "Ward B", 10000.0, 5, 10),
        make_ward("00168", "Ward C", 10000.0, 6, 10),
        make_ward("00169", "No POI", 10000.0, 0, 0),
    ]
    full = svc.analyze_market_gaps(rows, category="transit")
    full_by_code = {r["geo_code"]: r for r in full["results"]}

    filtered = svc.analyze_market_gaps(rows, category="transit", ward="00167")
    assert filtered["benchmark"] == full["benchmark"]
    assert filtered["total_wards"] == 4
    assert filtered["eligible_wards"] == 3
    assert filtered["results"] == [full_by_code["00167"]]
    assert filtered["results"][0]["rank"] == 2

    ineligible = svc.analyze_market_gaps(rows, category="transit", ward="00169")
    assert ineligible["results"] == [full_by_code["00169"]]
    assert ineligible["results"][0]["eligible"] is False
    assert ineligible["results"][0]["rank"] is None

    with pytest.raises(svc.WardNotFoundError):
        svc.analyze_market_gaps(rows, category="transit", ward="99999")

    for bad_ward in ("", "166", "0016a", "001660"):
        with pytest.raises(svc.InvalidParameterError):
            svc.analyze_market_gaps(rows, category="transit", ward=bad_ward)


@pytest.mark.parametrize("bad_category", ["misc", "other", "", "CAFE", "unknown"])
def test_invalid_category_rejected(bad_category: str):
    with pytest.raises(svc.InvalidParameterError):
        svc.analyze_market_gaps([], category=bad_category)


def test_sql_loaders_use_parameterized_queries_and_strict_filters(monkeypatch):
    calls: list[tuple[str, object]] = []

    def fake_query(sql: str, params: object = None) -> list[dict[str, object]]:
        calls.append((sql, params))
        return []

    monkeypatch.setattr(svc, "query", fake_query)

    svc.load_ward_poi_stats("transit")
    svc.load_sources()

    assert len(calls) == 2
    ward_sql, ward_params = calls[0]
    assert "transit" not in ward_sql
    assert ward_sql.count("%s") == 6
    assert ward_params == ("2025", "hn_plan", "01", "VN-2025", "osm_pois", "transit")
    assert "ST_Contains(w.geom, poi.geom)" in ward_sql
    assert "HAVING count(*) = 1" in ward_sql
    assert "poi.source_id = %s" in ward_sql
    assert "p.source_id = %s" in ward_sql

    src_sql, src_params = calls[1]
    assert src_sql.count("%s") == 3
    assert src_params == (["hn_plan", "osm_pois"], "01", "VN-2025")


def test_endpoint_get_market_gaps_routes_and_errors(monkeypatch):
    sample_rows = [
        make_ward("00166", "Dich Vong", 20000.0, 2, 10),
        make_ward("00167", "Yen Hoa", 20000.0, 6, 10),
    ]
    sample_sources = [
        {
            "source_id": "hn_plan",
            "name": "HN Plan 2025",
            "license": None,
            "geo_level": "xa_phuong",
            "url": None,
            "note": None,
        },
        {
            "source_id": "osm_pois",
            "name": "OSM POIs",
            "license": "ODbL",
            "geo_level": "point",
            "url": None,
            "note": None,
        },
    ]

    monkeypatch.setattr(svc, "load_ward_poi_stats", lambda _category: sample_rows)
    monkeypatch.setattr(svc, "load_sources", lambda: sample_sources)

    app = FastAPI()
    app.include_router(endpoint.router)
    client = TestClient(app)

    default_resp = client.get("/market/gaps")
    assert default_resp.status_code == 200
    payload = default_resp.json()
    assert payload["category"] == "cafe"
    assert len(payload["results"]) == 2
    assert payload["sources"] == sample_sources

    ward_resp = client.get("/market/gaps", params={"category": "transit", "ward": "00166"})
    assert ward_resp.status_code == 200
    ward_payload = ward_resp.json()
    assert ward_payload["category"] == "transit"
    assert [r["geo_code"] for r in ward_payload["results"]] == ["00166"]
    assert ward_payload["results"][0]["gap"] == 2.0

    assert client.get("/market/gaps", params={"category": "retail"}).status_code == 200
    assert client.get("/market/gaps", params={"category": "other"}).status_code == 422
    assert client.get("/market/gaps", params={"ward": "166"}).status_code == 422
    assert client.get("/market/gaps", params={"ward": "99999"}).status_code == 404

    direct = endpoint.get_market_gaps()
    assert direct["category"] == "cafe"
    assert len(direct["results"]) == 2
