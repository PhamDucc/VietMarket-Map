"""Nạp một batch dân số tỉnh; tổng dẫn xuất chỉ có giá trị khi đủ 34 mã cùng kỳ."""

import json
from decimal import Decimal
from typing import Any
from uuid import uuid4

import psycopg

from pipelines.extract.population_province import province_codes


def load(conn: psycopg.Connection, rows: list[dict[str, Any]], provenance: dict[str, Any]) -> dict[str, Any]:
    if not rows:
        raise ValueError("Batch rỗng.")
    if any(not isinstance(r["value"], Decimal) or not r["value"].is_finite() or r["value"] < 0 for r in rows):
        raise ValueError("Dân số cần Decimal hữu hạn không âm sau bước kiểm tra đầu vào.")
    conn.execute("SELECT pg_advisory_xact_lock(20251215,6)")
    first = rows[0]
    source = first["source_id"]
    codes = {r["geo_code"] for r in rows}
    period = first["period"]
    version = first["geography_version"]
    expected = province_codes()
    if (
        len(codes) != len(rows)
        or not codes <= expected
        or any(
            (r["period"], r["source_id"], r["geography_version"], r["unit"], r["source_url"])
            != (period, source, version, first["unit"], first["source_url"])
            for r in rows
        )
    ):
        raise ValueError("Batch chưa hợp lệ: mã trùng, sai danh mục hoặc trộn kỳ/nguồn/đơn vị/địa giới.")
    loaded = conn.execute(
        "SELECT geo_code,level,geography_version FROM admin_units WHERE geo_code=ANY(%s) FOR SHARE",
        (list(expected) + ["VN"],),
    ).fetchall()
    if {r[0] for r in loaded} != expected | {"VN"} or any(
        r[2] != version or r[1] != ("quoc_gia" if r[0] == "VN" else "tinh") for r in loaded
    ):
        raise ValueError("DB cần đủ catalog 34 tỉnh + VN cùng phiên bản trước khi nạp dân số.")
    total_source = "province_sum:" + source
    batch = uuid4().hex
    total = sum((r["value"] for r in rows), Decimal(0)) if codes == expected else None
    metadata = {
        **provenance,
        "batch_id": batch,
        "component_source": source,
        "included_codes": sorted(codes),
        "missing_codes": sorted(expected - codes),
        "method": "tổng 34 tỉnh cùng kỳ; không phân bổ xuống phường/ô",
        "publication_status": "chưa xác nhận sơ bộ/chính thức",
        "source_unit": first["unit"],
    }
    for sid, name, level in [
        (source, "Dân số trung bình cấp tỉnh — nguồn công bố", "tinh"),
        (total_source, "Dân số cả nước — tổng dẫn xuất từ 34 tỉnh", "quoc_gia"),
    ]:
        old = conn.execute("SELECT url FROM sources WHERE source_id=%s", (sid,)).fetchone()
        if old and old[0] != first["source_url"]:
            raise ValueError("source_id đã gắn URL khác; không thay nguồn ngầm.")
        conn.execute(
            """INSERT INTO sources(source_id,name,url,license,geo_level,note,accessed_at)
            VALUES (%s,%s,%s,'Chưa xác định điều khoản tái sử dụng',%s,%s,CURRENT_TIMESTAMP)
            ON CONFLICT(source_id) DO UPDATE SET note=EXCLUDED.note,accessed_at=CURRENT_TIMESTAMP""",
            (sid, name, first["source_url"], level, json.dumps(metadata, ensure_ascii=False)),
        )
    records = [
        (r["geo_code"], r["value"], source, {**metadata, "source_note": r.get("source_note")}) for r in rows
    ]
    records.append(("VN", total, total_source, metadata))
    for code, value, sid, quality in records:
        conn.execute(
            """INSERT INTO indicator_values(indicator_id,geo_code,period,value,unit,source_id,
            observation_status,geography_version,quality_flag)
            VALUES ('population',%s,%s,%s,'người',%s,'observed',%s,%s)
            ON CONFLICT(indicator_id,geo_code,period,source_id) DO UPDATE SET value=EXCLUDED.value,
            unit=EXCLUDED.unit,observation_status=EXCLUDED.observation_status,
            geography_version=EXCLUDED.geography_version,quality_flag=EXCLUDED.quality_flag""",
            (code, period, value, sid, version, json.dumps(quality, ensure_ascii=False)),
        )
    return {
        **metadata,
        "period": period,
        "geography_version": version,
        "provinces": len(rows),
        "national_population": str(total) if total is not None else None,
        "national_source": total_source,
    }
