import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from app.services.expansion import fold
from pipelines import market_expansion as imp


def listing() -> dict:
    return dict(
        record_id="sample-1",
        listing_type="APARTMENT_RENT_ASKING",
        price_unit="VND/month",
        price_vnd=13000000,
        confidence_score=0.78,
        longitude=105.8,
        latitude="",
        ward_code="",
        ward_name="",
        name="Mẫu thử",
        address_raw="Phố Mẫu",
        brand="",
        subcategory="apartment",
        category="flat",
        source_id="test",
        source_name="Test",
        source_license="test-only",
        source_updated_at="2026",
        confidence_level="medium_low",
        coordinate_method="none",
        coordinate_accuracy="none",
        area_m2=50,
    )


def test_partial_and_units() -> None:
    row = listing()
    r = imp.record(row, 1, 9)
    assert r[2] == "rent" and r[9:11] == (None, None) and r[-1] == 0
    with pytest.raises(ValueError, match="currency"):
        imp.record(dict(row, listing_type="APARTMENT_SALE_ASKING"), 1, 9)
    with pytest.raises(ValueError, match="coordinates"):
        imp.record(row, 1, 1)
    assert fold("  ĐỐng   Đa ") == "dong da"
    assert imp.record(dict(row, ward_name="Địa bàn cũ"), 1, 9)[8] == ""
    with pytest.raises(ValueError, match="price or area"):
        imp.record(dict(row, price_vnd=-1), 1, 9)


def test_manifest_and_atomic_failure(tmp_path: Path) -> None:
    path = tmp_path / "exports" / imp.PACKAGES[0]
    qa = path / "15_quality_reports"
    qa.mkdir(parents=True)
    blob = b"original"
    bad = path / "report"
    bad.write_bytes(b"modified")
    (qa / "manifest.json").write_text(
        json.dumps(
            {
                "file_count": 1,
                "files": [
                    {"path": "report", "size_bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
                ],
            }
        )
    )
    dest = tmp_path / "saved.sqlite"
    dest.write_bytes(blob)
    with pytest.raises(ValueError, match="checksum"):
        imp.build(tmp_path, dest, apply=True)
    assert dest.read_bytes() == blob


def test_duplicate_keys_and_verification_are_blocked() -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(imp.SCHEMA)
        db.execute("INSERT INTO records(id) VALUES ('a')")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO records(id) VALUES ('a')")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE records SET verified=1")
