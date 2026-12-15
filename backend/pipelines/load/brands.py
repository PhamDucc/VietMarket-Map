"""Lưu nguồn thương hiệu trong brand_source hiện có; không sửa bằng chứng xác minh."""

import json
from typing import Any

import psycopg
from psycopg.rows import dict_row

from pipelines.transform.brands import METHOD, timestamp


def evidence(value: str | None) -> dict[str, Any] | None:
    try:
        parsed = json.loads(value or "null")
    except (ValueError, TypeError):
        return None
    return parsed if isinstance(parsed, dict) and parsed.get("method_version") == METHOD else None


def load(
    conn: psycopg.Connection, records: dict[str, dict[str, Any]], coverage: dict[str, Any]
) -> dict[str, int]:
    counts = dict(updated=0, unchanged=0, protected=0, missing_tags=0, outside_or_not_loaded=0)
    conn.execute("SELECT pg_advisory_xact_lock(20251215,2)")
    for osm_id, item in records.items():
        row = conn.execute(
            """SELECT brand,brand_source,source_id FROM pois WHERE osm_id=%s AND category='cafe'
            AND ST_Covers(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326),geom) FOR UPDATE""",
            (osm_id, json.dumps(coverage)),
        ).fetchone()
        if not row:
            counts["outside_or_not_loaded"] += 1
            continue
        old_brand, old_source, source_id = row
        new = item["evidence"]
        if not any(new["raw_tags"].values()):
            counts["missing_tags"] += 1
            continue  # Thiếu tag trong lần tải không xóa bằng chứng đã biết.
        previous = evidence(old_source)
        if source_id != "osm_pois" or (previous is None and (old_brand or old_source)):
            counts["protected"] += 1
            continue
        if previous:
            old_time = timestamp(previous.get("snapshot_at"))
            new_time = timestamp(new.get("snapshot_at"))
            if old_brand == item["brand"] and previous == new:
                counts["unchanged"] += 1
                continue
            # Không ghi đè nguồn khi không chứng minh được snapshot mới hơn.
            if not old_time or not new_time or new_time <= old_time:
                counts["protected"] += 1
                continue
        conn.execute(
            "UPDATE pois SET brand=%s,brand_source=%s WHERE osm_id=%s",
            (item["brand"], json.dumps(new, ensure_ascii=False), osm_id),
        )
        counts["updated"] += 1
    return counts


def export(conn: psycopg.Connection, ward: str, coverage: dict[str, Any]) -> dict[str, Any]:
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """SELECT id,osm_id,name,brand,brand_source,verify_status,observed_at::text
            FROM pois WHERE source_id='osm_pois' AND category='cafe'
            AND ST_Covers(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326),geom) ORDER BY osm_id""",
            (json.dumps(coverage),),
        )
        rows = cursor.fetchall()
        cursor.execute(
            """SELECT c.batch_id,c.status,c.accessed_at::text,c.metadata FROM data_coverage c
            JOIN admin_units a ON a.geo_code=%s WHERE c.source_id='osm_pois' AND c.layer='pois'
            AND c.period='snapshot' AND ST_Intersects(c.geom,a.geom)
            AND (c.metadata->>'ward_code' IS NULL OR c.metadata->>'ward_code'=%s)
            ORDER BY c.accessed_at DESC,c.coverage_id DESC LIMIT 1""",
            (ward, ward),
        )
        source_coverage = cursor.fetchone()
    groups: dict[str, dict[str, Any]] = {}
    identified = 0
    for row in rows:
        original_source = row.pop("brand_source")
        proof = evidence(original_source)
        row["evidence"] = proof
        row["other_brand_source"] = original_source if proof is None else None
        row["eligible_for_competition"] = row["verify_status"] not in ("closed", "invalid")
        key = None
        if proof and proof.get("resolution") in ("brand_tag", "wikidata_only"):
            qid = proof.get("brand_wikidata")
            key = (
                f"wikidata:{qid}" if qid else f"brand-tag:{row['brand'].casefold()}" if row["brand"] else None
            )
        row["candidate_group"] = key
        identified += key is not None
        if key and row["eligible_for_competition"]:
            group = groups.setdefault(key, {"identity": key, "brands": [], "osm_ids": [], "poi_ids": []})
            group["osm_ids"].append(row["osm_id"])
            group["poi_ids"].append(row["id"])
            if row["brand"] and row["brand"] not in group["brands"]:
                group["brands"].append(row["brand"])
    return {
        "ward_code": ward,
        "method_version": METHOD,
        "fetch_buffer_m": 800,
        "source_coverage": source_coverage,
        "cafes_in_loaded_scope": len(rows),
        "identified_by_tags": identified,
        "unresolved_or_other_evidence": len(rows) - identified,
        "identified_fraction": identified / len(rows) if rows else None,
        "candidate_groups": [groups[key] for key in sorted(groups)],
        "pois": rows,
        "limitations": [
            "Tập ứng viên từ tag OSM, chưa xác minh chuỗi/hoạt động độc lập.",
            "Chỉ tính amenity=cafe trong dữ liệu đã nạp và vùng đệm phường 800 m; coverage có thể partial.",
            "Không gán chuỗi từ tên quán, không bổ sung mapping tên khi chưa có nguồn.",
            "Dùng osm_ids với compute(excluded_ids=...) khi kiểm chứng C; poi_ids là khóa số nội bộ.",
            "Tỷ lệ có tag trên tập đã nạp không phải tỷ lệ bao phủ mọi quán thực tế.",
        ],
    }
