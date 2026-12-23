"""Guard the distinction between feature rows, directory entries, and positions."""

import pytest

from pipelines.export_company_display import reconcile, safe


def marker(tier, x=105.8):
    return {
        "geometry": {"type": "Point", "coordinates": [x, 21]},
        "properties": {"tier": tier, "site_id": "record", "ward_code": "00123", "name": "A", "address": "B"},
    }


def test_guides_share_one_site():
    features = [marker("G"), marker("F", 105.81)]
    summary = {
        "tiers": {"G": 1, "F": 1},
        "summary": {"point_sites": 1, "positions": 2, "point_wards": 1, "sample_sites": 0},
        "wards": [{"ward": "00123", "point_sites": 1, "positions": 2, "samples": []}],
    }
    assert len(reconcile(features, summary)["record"]) == 2
    with pytest.raises(ValueError, match="Duplicate"):
        reconcile(features + [features[0]], summary)
    with pytest.raises(ValueError, match="Overlapping"):
        reconcile(features + [marker("T")], summary)
    summary["wards"][0]["samples"].append({"site_id": "record"})
    with pytest.raises(ValueError, match="Area sample"):
        reconcile(features, summary)


def test_export_prevents_formula_injection():
    assert safe(" =HYPERLINK()").startswith("'")
    assert safe("00123") == "00123"
    assert safe(0.2) == 0.2
