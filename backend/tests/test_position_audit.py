import json
import sqlite3

from app.services.position_audit import audit


def test_shared_boundary_and_missing_ward(tmp_path):
    path = tmp_path / "data.json"
    path.write_text(
        json.dumps(
            dict(
                features=[
                    dict(
                        properties=dict(ma_xa="A"),
                        geometry=dict(type="Polygon", coordinates=[[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]]),
                    )
                ]
            )
        )
    )
    db = sqlite3.connect(":memory:")
    db.execute("create table records(ward,lon,lat,layer,method,verified)")
    db.executemany(
        "insert into records values(?,?,?,?,?,?)",
        [
            ("A", 0, 0, "base", "V", 1),
            ("A", 0, 0, "base", "A", 0),
            ("A", 2, 3, "base", "G", 0),
            ("B", 3, 3, "additional", "address", 0),
            ("A", 2, 5, "refinement", "address", 0),
        ],
    )
    r = audit(db, path)
    assert (r["records"], r["positions"], r["numbered"], r["numbered_positions"]) == (4, 3, 3, 2)
    assert (r["outside"], r["unchecked"], r["approved_positions"]) == (1, 1, 1)
    assert audit(db, tmp_path / "missing")["unchecked"] == 4
    db.close()
