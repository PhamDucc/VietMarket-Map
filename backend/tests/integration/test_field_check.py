from datetime import date

import psycopg
import pytest

from pipelines import field_check, field_forms
from pipelines.load import common

pytestmark = pytest.mark.db


def test_only_open_osm_places_become_verified(db_url, tmp_path, monkeypatch):
    monkeypatch.setattr(common, "connect", lambda: psycopg.connect(db_url))
    (tmp_path / "processed").mkdir()
    with psycopg.connect(db_url) as conn:
        found = conn.execute("SELECT osm_id FROM pois WHERE category='cafe' ORDER BY id LIMIT 2").fetchall()
    ids = [r[0] for r in found]
    path = tmp_path / "phieu.xlsx"
    today = date.today()

    def form(second: str) -> None:
        path.unlink(missing_ok=True)
        pairs = [(ids[0], field_check.OPEN), (second, field_check.CLOSED)]
        rows = [
            [i, 1, "Quán", "Phố Mẫu", "", today, result, None, None, None, "OpenStreetMap", rid]
            for i, (rid, result) in enumerate(pairs, 1)
        ]
        field_forms.write(path, "Thử", field_check.COLUMNS, rows, 0, [])

    def verified() -> list[bool]:
        with psycopg.connect(db_url) as conn:
            return [
                conn.execute("SELECT verified FROM pois WHERE osm_id=%s", (i,)).fetchone()[0] for i in ids
            ]

    before = verified()
    try:
        form("node/khong-co")
        with pytest.raises(SystemExit, match="Không tìm thấy"):
            field_check.load(path, tmp_path, apply=True)
        assert verified() == before
        form(ids[1])
        field_check.load(path, tmp_path, apply=True)
        assert verified() == [True, False]
        assert (tmp_path / "processed/field_check.json").is_file()
    finally:
        with psycopg.connect(db_url) as conn:
            for rid, value in zip(ids, before, strict=True):
                conn.execute("UPDATE pois SET verified=%s WHERE osm_id=%s", (value, rid))
            common.refresh(conn)
