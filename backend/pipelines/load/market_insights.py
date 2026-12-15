"""Chỉ ghi nguồn và market_insights; không suy thống kê khảo sát hoặc D theo ô."""

import json
from typing import Any

import psycopg

from pipelines.transform.market_insights import KEY


def load(conn: psycopg.Connection, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Caller quản lý transaction cho toàn đợt nhập; không commit từng dòng."""
    if not rows:
        raise ValueError("Không nhập batch rỗng.")
    conn.execute("SELECT pg_advisory_xact_lock(20251215,8)")
    first = rows[0]
    if any(
        (r["source_id"], r["source_version"], r["source_url"])
        != (first["source_id"], first["source_version"], first["source_url"])
        for r in rows
    ):
        raise ValueError("Một lần nhập chỉ nhận một bản nghiên cứu và URL nguồn.")
    old = conn.execute("SELECT url FROM sources WHERE source_id=%s", (first["source_id"],)).fetchone()
    if old and old[0] != first["source_url"]:
        raise ValueError("source_id đã gắn URL khác; dùng nguồn/phiên bản riêng.")
    conn.execute(
        """INSERT INTO sources(source_id,name,url,license,geo_level,note,accessed_at)
        VALUES (%s,%s,%s,'Chưa xác định điều khoản tái sử dụng báo cáo','phạm vi nghiên cứu',%s,CURRENT_TIMESTAMP)
        ON CONFLICT(source_id) DO UPDATE SET accessed_at=CURRENT_TIMESTAMP""",
        (first["source_id"], first["source_name"], first["source_url"], first["limitations"]),
    )
    for row in rows:
        # Phiên bản đã nhập gắn với đúng PDF, không thay PDF ngầm dưới cùng phiên bản.
        old_hash = conn.execute(
            "SELECT DISTINCT metadata->>'raw_sha256' FROM market_insights WHERE source_id=%s AND source_version=%s",
            (row["source_id"], row["source_version"]),
        ).fetchall()
        if any(checksum != row["metadata"].get("raw_sha256") for (checksum,) in old_hash):
            raise ValueError("Phiên bản nguồn đã gắn PDF khác; cần kiểm tra và tạo phiên bản mới.")
        conn.execute(
            """INSERT INTO market_insights(source_id,source_version,indicator_id,segment,period,
            geography_scope,population_scope,study_sample_size,denominator,value,unit,method,
            source_page,source_url,limitations,metadata)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
            ON CONFLICT(source_id,source_version,indicator_id,segment,period,geography_scope,population_scope)
            DO UPDATE SET study_sample_size=EXCLUDED.study_sample_size,denominator=EXCLUDED.denominator,
            value=EXCLUDED.value,unit=EXCLUDED.unit,method=EXCLUDED.method,source_page=EXCLUDED.source_page,
            limitations=EXCLUDED.limitations,metadata=EXCLUDED.metadata""",
            (
                *[row[field] for field in KEY],
                *[
                    row[field]
                    for field in (
                        "study_sample_size",
                        "denominator",
                        "value",
                        "unit",
                        "method",
                        "source_page",
                        "source_url",
                        "limitations",
                    )
                ],
                json.dumps(row["metadata"], ensure_ascii=False),
            ),
        )
    return {
        "source_id": first["source_id"],
        "source_version": first["source_version"],
        "upserted": len(rows),
        "local_survey": {
            "sample_size": 0,
            "insufficient_sample": True,
            "survey_status": "not_collected",
            "d_raw": None,
        },
        "insights": [{**r, "value": str(r["value"]) if r["value"] is not None else None} for r in rows],
    }
