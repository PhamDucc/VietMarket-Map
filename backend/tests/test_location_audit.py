from typing import Any

from app.services.company_review import group_key, review
from app.services.location_audit import audit


def entry(tier: str, lon: float | None = None, **kw: Any) -> dict[str, Any]:
    return dict(
        site_id="x",
        name="Test",
        kind="",
        registration_code="",
        basis="unknown",
        industry="",
        tier=tier,
        address="12 Ngõ A, Hà Nội",
        longitude=lon,
        latitude=21,
        **kw,
    )


def test_conflict_precedes_filter_and_does_not_promote_guides() -> None:
    rows = [entry("A", 105.8), entry("C", 105.801), entry("R", guide_tier="T"), entry("R")]
    rows[1]["address"] = "12 ngõ A, TP. Hà Nội, Việt Nam"
    rows[1]["basis"] = "registration"
    data = review(rows, "", 0, 10, basis="unknown", accuracy="check")
    assert data["location_counts"] == {"check": 2, "guide": 1, "missing": 1}
    assert data["matched"] == 1 and data["companies"][0]["tier"] == "A"
    assert rows[2]["longitude"] is None and rows[2]["accuracy"] == "guide"


def test_flags_and_boundaries() -> None:
    rows = [
        entry("V", 105.8),
        entry("A", 105.8001, road_gap_m=60),
        entry("I", 105.8),
        entry("E", 105.8, road_gap_m=60.1, inside_ward=False),
    ]
    assert audit(rows, group_key) == {"verified": 1, "strong": 1, "estimate": 1, "check": 1}
    assert len(rows[3]["location_flags"]) == 2
    assert rows[3]["tier"] == "E"
