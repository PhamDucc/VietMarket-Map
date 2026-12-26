from importlib.util import find_spec

import pytest

from pipelines.submission import STEPS, cache_snapshot, main


def test_pipeline_modules():
    assert all(find_spec("pipelines." + step[0]) for step in STEPS)


def test_guard(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://production")
    with pytest.raises(RuntimeError, match="compose.submit"):
        main()


def test_cache(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    dest = tmp_path / "cache"
    with pytest.raises(RuntimeError, match="coffee"):
        cache_snapshot(source, dest)
    for name in (
        "coffee.json",
        "outlets.sqlite",
        "company_coverage.sqlite",
        "market_expansion.sqlite",
        "alley_audit.json",
        "ignored",
    ):
        (source / name).write_bytes(b"old")
    cache_snapshot(source, dest)
    (source / "coffee.json").write_bytes(b"updated")
    assert (dest / "coffee.json").read_bytes() == b"old"
    cache_snapshot(source, dest)
    assert (dest / "coffee.json").read_bytes() == b"updated"
    assert len(list(dest.iterdir())) == 5
