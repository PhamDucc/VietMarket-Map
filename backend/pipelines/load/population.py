"""Ghi chỉ tiêu dân số vào indicator_values; xuất mẫu CSV để nhóm điền số công bố."""

import csv
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import psycopg


def replace_worldpop(conn: psycopg.Connection, rows: list[tuple[str, str, int | None, str]]) -> None:
    """Upsert đúng mã/kỳ; không xóa dân số ngoài phạm vi yêu cầu."""
    keys = [(r[0], r[1]) for r in rows]
    if len(set(keys)) != len(keys) or any(r[2] is not None and r[2] < 0 for r in rows):
        raise ValueError("Trùng mã/kỳ hoặc dân số âm.")
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO indicator_values
               (indicator_id,geo_code,period,value,unit,source_id,observation_status,quality_flag,geography_version)
               VALUES ('population',%s,%s,%s,'người','worldpop','modeled',%s,
                       (SELECT geography_version FROM admin_units WHERE geo_code=%s))
               ON CONFLICT(indicator_id,geo_code,period,source_id) DO UPDATE
               SET value=EXCLUDED.value,quality_flag=EXCLUDED.quality_flag,
                   observation_status='modeled',geography_version=EXCLUDED.geography_version""",
            [(*r, r[0]) for r in rows],
        )


def upsert_manual(conn: psycopg.Connection, rows: Iterable[dict[str, Any]], status: str) -> tuple[int, int]:
    """Khớp từng dòng CSV với địa bàn theo mã, rồi theo tên không dấu. Trả về (đã nạp, bỏ qua)."""
    ok = skipped = 0
    with conn.cursor() as cur:
        for row in rows:
            if row["population"] is None:
                skipped += 1
                continue
            cur.execute("SELECT geo_code FROM admin_units WHERE geo_code=%s", (row.get("geo_code"),))
            hit = cur.fetchone()
            if not hit:
                cur.execute(
                    "SELECT geo_code FROM admin_units WHERE unaccent(lower(name))=unaccent(lower(%s))",
                    (row.get("name", ""),),
                )
                hit = cur.fetchone()
            if not hit:
                print("Không khớp địa bàn:", row)
                skipped += 1
                continue
            cur.execute(
                """INSERT INTO indicator_values
                           (indicator_id,geo_code,period,value,unit,source_id,observation_status,quality_flag)
                           VALUES ('population',%s,%s,%s,'người','pop_manual',%s,%s)
                           ON CONFLICT (indicator_id,geo_code,period,source_id)
                           DO UPDATE SET value=EXCLUDED.value, observation_status=EXCLUDED.observation_status,
                                         quality_flag=EXCLUDED.quality_flag""",
                (
                    hit[0],
                    row.get("period") or "n/a",
                    row["population"],
                    status,
                    row.get("source_note") or None,
                ),
            )
            ok += 1
    conn.commit()
    return ok, skipped


def export_template(conn: psycopg.Connection, path: Path) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT geo_code, name FROM admin_units ORDER BY name")
        rows = cur.fetchall()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(["geo_code", "name", "population", "period", "source_note"])
        for code, name in rows:
            wr.writerow([code, name, "", "2024", ""])
    return len(rows)
