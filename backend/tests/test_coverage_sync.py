import sqlite3
from contextlib import closing
from types import SimpleNamespace

import psycopg
import pytest
from psycopg.rows import dict_row

from pipelines import coverage_sync as sync
from pipelines.company_coverage import publish, stamp, store


def test_guard_and_writers(tmp_path):
    with pytest.raises(ValueError):
        sync.guard({"active": 100, "previous": 50}, 100, 40)
    assert sync.sync_once(tmp_path) == "unprovisioned"
    old = tmp_path / "old.sqlite"
    new = tmp_path / "new.sqlite"
    new.write_bytes(b"new")
    assert publish(new, old, None)
    expected = stamp(old)
    old.write_bytes(b"newer")
    new.write_bytes(b"stale")
    assert not publish(new, old, expected)
    assert old.read_bytes() == b"newer"


def test_refresh_keeps_verified_ids_and_rechecks_before_publish(tmp_path, monkeypatch):
    for part in sync.INPUTS:
        source = tmp_path / part
        source.parent.mkdir(exist_ok=True)
        source.touch()
    target = tmp_path / "processed/company_coverage.sqlite"

    def row(sid, name):
        return dict(
            site_id=sid,
            name=name,
            address="5 Thái Hà",
            registration_code=None,
            review="verified",
            tier="V",
            ward_code="00001",
            lon=105.8,
            lat=21.0,
            method="reviewed",
            source="test",
        )

    def fake(*args, registry):
        return SimpleNamespace(
            sites=registry[0],
            live=registry[1],
            new={},
            held={},
            audit={},
            upgrades={},
            preferred={},
            original={},
            checks={},
            before={},
            inputs={},
            geo=SimpleNamespace(names={"00001": "Test"}),
        )

    a = [row("one", "A")]
    b = [row("one", "B")]
    with closing(sqlite3.connect(target)) as db:
        store(db, fake(registry=sync.as_registry(a)))
    initial = target.read_bytes()
    monkeypatch.setattr(sync, "reconcile", fake)
    monkeypatch.setattr(sync, "read_registry", lambda _: [row("two", "B")])
    with pytest.raises(ValueError, match="downgraded"):
        sync.refresh(None, tmp_path)
    reads = iter([a, b])
    monkeypatch.setattr(sync, "read_registry", lambda _: next(reads))
    assert sync.refresh(None, tmp_path) == "superseded"
    assert target.read_bytes() == initial
    monkeypatch.setattr(sync, "read_registry", lambda _: b)
    assert sync.refresh(None, tmp_path) == "published"
    assert sync.refresh(None, tmp_path) == "unchanged"
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT name,verified FROM records").fetchall() == [("B", 1)]


@pytest.mark.db
def test_registry_query_in_postgis(db_url):
    with psycopg.connect(db_url, autocommit=True, row_factory=dict_row) as conn:
        try:
            conn.execute("""INSERT INTO company_locations(site_id,name,address,address_norm,source)
             VALUES ('test-coverage-sync','Local test','5 Duong A','5 duong a','test')""")
            rows = sync.read_registry(conn)
            sites, live = sync.as_registry(rows)
            assert "test-coverage-sync" not in live
            assert sites["test-coverage-sync"].name == "Local test"
            conn.execute("UPDATE company_locations SET name='Changed' WHERE site_id='test-coverage-sync'")
            assert sync.read_registry(conn) != rows
        finally:
            conn.execute("DELETE FROM company_locations WHERE site_id='test-coverage-sync'")
