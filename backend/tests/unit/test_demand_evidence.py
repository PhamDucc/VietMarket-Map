import copy
from typing import Any

import pytest

from app.services.demand_evidence import SEGMENT_KEYS, demand_evidence


def make_segments_payload(
    *,
    ward: str = "00166",
    name: str = "Phường Mẫu",
    population: float | None = 20000.0,
    observed_pois: int = 30,
    observed_cafes: int = 5,
    counts: dict[str, int] | None = None,
    sources: list[str] | None = None,
) -> dict[str, Any]:
    raw_counts = counts or {}
    segments = [
        {
            "segment": key,
            "hypothesis": f"Nhóm {key}",
            "anchors": raw_counts.get(key, 0),
            "per_10k_residents": None,
            "evidence": "observed" if raw_counts.get(key, 0) else "not_observed",
        }
        for key in SEGMENT_KEYS
    ]
    return {
        "ward": ward,
        "name": name,
        "population": population,
        "observed_pois": observed_pois,
        "observed_cafes": observed_cafes,
        "segments": segments,
        "sources": ["osm_pois", "hn_plan 2025"] if sources is None else sources,
        "note": "stub",
    }


def test_demand_evidence_sufficient_signals_ranking_and_separation():
    base = make_segments_payload(
        population=20000.0,
        observed_pois=25,
        observed_cafes=4,
        counts={"office": 6, "education": 3, "transit": 1, "market": 0},
    )
    snapshot = copy.deepcopy(base)

    result = demand_evidence(base)
    assert base == snapshot

    assert result["ward"] == "00166"
    assert result["name"] == "Phường Mẫu"
    assert result["status"] == "sufficient"
    assert result["survey_used"] is False
    assert result["measured_demand"] is None
    assert result["measured_purchasing_power"] is None
    assert result["sources"] == ["osm_pois", "hn_plan 2025"]

    obs = result["observations"]
    assert obs["total_anchors"] == 10
    assert obs["observed_segment_count"] == 3
    assert obs["ranking_basis"] == "per_10k_residents"
    assert obs["leading_segments"] == ["office"]
    assert obs["has_tie"] is False
    assert obs["has_top_tie"] is False
    assert [(s["segment"], s["rank"], s["tied"], s["signal_level"]) for s in obs["signals"]] == [
        ("office", 1, False, "leading"),
        ("education", 2, False, "secondary"),
        ("transit", 3, False, "secondary"),
        ("market", None, False, "not_observed"),
    ]
    assert obs["signals"][0]["per_10k_residents"] == 3.0
    assert obs["signals"][0]["share_of_anchors"] == 0.6
    assert obs["signals"][1]["per_10k_residents"] == 1.5
    assert obs["signals"][2]["share_of_anchors"] == 0.1
    assert obs["signals"][3]["per_10k_residents"] == 0.0

    hyps = result["hypotheses"]
    assert [h["segment"] for h in hyps] == ["office", "education", "transit"]
    for h in hyps:
        assert h["segment_hypothesis"]
        assert h["need_hypothesis"]
        assert h["product_options"]
        assert h["secondary_checks"]
        assert h["measured_customers"] is None
        assert h["measured_purchase_rate"] is None
        assert h["measured_purchasing_power"] is None

    assert any("Chợ" in msg for msg in result["missing_data"])
    assert any("không phải số khách" in msg for msg in result["limitations"])
    assert any("sức mua" in msg for msg in result["limitations"])
    assert "Không khẳng định số khách" in result["note"]


def test_demand_evidence_ties_at_top_middle_and_all_four():
    top_tie = demand_evidence(
        make_segments_payload(counts={"education": 4, "office": 4, "transit": 2, "market": 2})
    )
    obs_top = top_tie["observations"]
    assert obs_top["has_tie"] is True
    assert obs_top["has_top_tie"] is True
    assert obs_top["leading_segments"] == ["education", "office"]
    assert [(s["segment"], s["rank"], s["tied"], s["signal_level"]) for s in obs_top["signals"]] == [
        ("education", 1, True, "tied_leading"),
        ("office", 1, True, "tied_leading"),
        ("transit", 3, True, "secondary"),
        ("market", 3, True, "secondary"),
    ]
    assert any("đồng hạng dẫn đầu" in msg for msg in top_tie["limitations"])

    middle_tie = demand_evidence(
        make_segments_payload(counts={"office": 8, "education": 3, "transit": 3, "market": 1})
    )
    obs_mid = middle_tie["observations"]
    assert obs_mid["has_tie"] is True
    assert obs_mid["has_top_tie"] is False
    assert obs_mid["leading_segments"] == ["office"]
    assert [(s["segment"], s["rank"], s["tied"], s["signal_level"]) for s in obs_mid["signals"]] == [
        ("office", 1, False, "leading"),
        ("education", 2, True, "secondary"),
        ("transit", 2, True, "secondary"),
        ("market", 4, False, "secondary"),
    ]

    all_four = demand_evidence(
        make_segments_payload(counts={"education": 2, "office": 2, "transit": 2, "market": 2})
    )
    obs_all = all_four["observations"]
    assert obs_all["leading_segments"] == ["education", "office", "transit", "market"]
    assert all(
        s["rank"] == 1 and s["tied"] and s["signal_level"] == "tied_leading" for s in obs_all["signals"]
    )


def test_demand_evidence_insufficient_when_missing_pois_or_no_anchors():
    no_pois = demand_evidence(make_segments_payload(observed_pois=0, observed_cafes=0, counts={}))
    assert no_pois["status"] == "insufficient_signals"
    assert no_pois["observations"]["ranking_basis"] is None
    assert no_pois["observations"]["total_anchors"] == 0
    assert no_pois["observations"]["leading_segments"] == []
    assert no_pois["hypotheses"] == []
    assert all(
        s["rank"] is None and s["per_10k_residents"] is None for s in no_pois["observations"]["signals"]
    )
    assert any("Chưa ghi nhận POI osm_pois" in msg for msg in no_pois["missing_data"])

    no_anchors = demand_evidence(make_segments_payload(observed_pois=6, observed_cafes=0, counts={}))
    assert no_anchors["status"] == "insufficient_signals"
    assert no_anchors["observations"]["ranking_basis"] is None
    assert no_anchors["hypotheses"] == []
    assert any("4 nhóm" in msg for msg in no_anchors["missing_data"])
    assert any("quán cà phê" in msg for msg in no_anchors["missing_data"])


@pytest.mark.parametrize("bad_pop", [None, 0, -100, True])
def test_demand_evidence_partial_when_population_missing_or_non_positive(bad_pop: Any):
    result = demand_evidence(
        make_segments_payload(
            population=bad_pop,
            observed_pois=12,
            observed_cafes=2,
            counts={"transit": 5, "market": 2},
        )
    )
    assert result["status"] == "partial_no_population"
    obs = result["observations"]
    assert obs["population"] is None
    assert obs["ranking_basis"] == "anchors"
    assert obs["leading_segments"] == ["transit"]
    assert all(s["per_10k_residents"] is None for s in obs["signals"])
    assert [h["segment"] for h in result["hypotheses"]] == ["transit", "market"]
    assert any("hn_plan 2025" in msg for msg in result["missing_data"])


def test_demand_evidence_reordered_partial_segments_and_invalid_inputs():
    partial_base = {
        "ward": "00167",
        "name": "Phường Yên Hòa",
        "population": 10000,
        "observed_pois": 10,
        "observed_cafes": 1,
        "segments": [
            {"segment": "market", "anchors": 3},
            {"segment": "ignored_group", "anchors": 99},
            {"segment": "education", "anchors": 1},
        ],
        "sources": [],
    }
    res = demand_evidence(partial_base)
    assert res["status"] == "sufficient"
    assert res["sources"] == ["osm_pois", "hn_plan 2025"]
    assert [s["segment"] for s in res["observations"]["signals"]] == [
        "market",
        "education",
        "office",
        "transit",
    ]
    assert res["observations"]["total_anchors"] == 4

    with pytest.raises(ValueError):
        demand_evidence("invalid")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        demand_evidence(make_segments_payload(observed_pois=-1))
    with pytest.raises(ValueError):
        demand_evidence(make_segments_payload(counts={"office": -2}))
    with pytest.raises(ValueError):
        demand_evidence(make_segments_payload(counts={"office": True}))  # type: ignore[dict-item]
    with pytest.raises(ValueError):
        demand_evidence({"ward": "00166", "segments": "not-a-list"})
