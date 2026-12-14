"""Nạp cây hành chính trong một transaction; mặc định xem trước và rollback."""

import json
from typing import Any

import psycopg
from psycopg import sql

SOURCE_ID = "admin_osm_2026_12_15"
GEOGRAPHY_VERSION = "catalog-2025-07-01_osm-2026-12-15"


def load(
    conn: psycopg.Connection,
    rows: list[dict[str, Any]],
    manifest: dict[str, Any],
    *,
    apply: bool = False,
) -> dict[str, Any]:
    report: dict[str, Any] = {
        "applied": apply,
        "units": len(rows),
        "remapped": [],
        "geometry": [],
        "warnings": [
            "Hình học OSM không phải ranh giới pháp lý hoặc diện tích đất liền chính thức.",
            "valid_from chưa xác minh; ngày danh mục và ngày tải không phải ngày hiệu lực hình học.",
        ],
    }
    with conn.transaction(force_rollback=not apply):
        # Chặn hai lần nạp hành chính chạy đồng thời, kể cả chạy xem trước.
        conn.execute("SELECT pg_advisory_xact_lock(20251215, 3)")
        conn.execute(
            """INSERT INTO sources(source_id,name,url,license,geo_level,note,accessed_at)
            VALUES (%s,%s,%s,'ODbL 1.0','quốc gia/tỉnh/phường',%s,%s)
            ON CONFLICT(source_id) DO UPDATE SET note=EXCLUDED.note,accessed_at=EXCLUDED.accessed_at""",
            (
                SOURCE_ID,
                "Ranh giới OSM đối chiếu danh mục hành chính 01/07/2025",
                "https://www.openstreetmap.org/copyright",
                json.dumps(manifest, ensure_ascii=False),
                manifest["accessed_at"],
            ),
        )
        for row in rows:
            code = row["geo_code"]
            geom = json.dumps(row["geom"])
            measurements = conn.execute(
                "SELECT ST_Area(g::geography)/1e6,ST_NumGeometries(g) "
                "FROM (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s),4326) g) t",
                (geom,),
            ).fetchone()
            assert measurements is not None
            area, parts = measurements
            # Ngưỡng chỉ phát hiện lỗi đơn vị/đảo tọa độ; không thay số diện tích chính thức.
            low, high = {"quoc_gia": (200000, 800000), "tinh": (100, 100000), "xa_phuong": (0.1, 100)}[
                row["level"]
            ]
            if not low <= area <= high:
                raise ValueError(f"Diện tích bất thường: {code} = {area} km².")
            report["geometry"].append({"geo_code": code, "area_km2": area, "parts": parts})
            existing = conn.execute(
                """SELECT ST_Equals(geom,ST_SetSRID(ST_GeomFromGeoJSON(%s),4326))
                FROM admin_units WHERE geo_code=%s FOR UPDATE""",
                (geom, code),
            ).fetchone()
            if existing and not existing[0]:
                raise ValueError(f"{code}: hình đã tồn tại khác phiên bản; cần đối soát riêng.")
            conn.execute(
                """INSERT INTO admin_units(geo_code,name,level,parent_code,valid_from,
                geography_version,source_id,geom)
                VALUES (%s,%s,%s,%s,NULL,%s,%s,ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)))
                ON CONFLICT(geo_code) DO UPDATE SET name=EXCLUDED.name,level=EXCLUDED.level,
                parent_code=EXCLUDED.parent_code,geography_version=EXCLUDED.geography_version,
                source_id=EXCLUDED.source_id""",
                (code, row["name"], row["level"], row["parent_code"], GEOGRAPHY_VERSION, SOURCE_ID, geom),
            )
            # Ngày tra danh mục không chứng minh ngày hình học OSM bắt đầu có hiệu lực.
            # Giữ valid_from NULL (hoặc giá trị đã được đối soát trước đó).
            if row.get("osm_id"):
                legacy = "OSM-R" + row["osm_id"].split("/")[1]
                if _remap(conn, legacy, code):
                    report["remapped"].append({"old": legacy, "new": code})
        # Ward phải nằm trong Hà Nội, không âm thầm cắt phần hình lệch khỏi nguồn.
        ward_fraction = conn.execute("""SELECT
            ST_Area(ST_Intersection(w.geom,p.geom)::geography)/ST_Area(w.geom::geography)
            FROM admin_units w JOIN admin_units p ON p.geo_code=w.parent_code
            WHERE w.geo_code='00166'""").fetchone()
        if not ward_fraction or ward_fraction[0] < 0.999:
            raise ValueError("Phường Cầu Giấy không nằm đủ trong Hà Nội; cần đối soát hình.")
        report["ward_inside_parent_fraction"] = ward_fraction[0]
        conn.execute("REFRESH MATERIALIZED VIEW area_stats")
    return report


def _remap(conn: psycopg.Connection, old: str, new: str) -> bool:
    legacy = conn.execute("SELECT 1 FROM admin_units WHERE geo_code=%s FOR UPDATE", (old,)).fetchone()
    if not legacy:
        return False
    # Chặn mọi FK phụ thuộc (kể cả migration của thành viên khác); không dựa vào cascade.
    refs = conn.execute("""SELECT c.conrelid::regclass::text,a.attname
        FROM pg_constraint c JOIN pg_attribute a
          ON a.attrelid=c.conrelid AND a.attnum=ANY(c.conkey)
        WHERE c.contype='f'
          AND c.confrelid IN ('admin_units'::regclass,'geo_entities'::regclass)
          AND c.conrelid NOT IN ('admin_units'::regclass,'indicator_values'::regclass)""").fetchall()
    for table, column in refs:
        counted = conn.execute(
            sql.SQL("SELECT count(*) FROM {} WHERE {}=%s").format(sql.SQL(table), sql.Identifier(column)),
            (old,),
        ).fetchone()
        assert counted is not None
        count = counted[0]
        if count:
            raise ValueError(f"{old}: còn {count} tham chiếu tại {table}; cần chuyển riêng trước.")
    if conn.execute("SELECT 1 FROM admin_units WHERE parent_code=%s LIMIT 1", (old,)).fetchone():
        raise ValueError(f"{old}: còn địa bàn con; cần đối soát quan hệ cha trước.")
    collision = conn.execute(
        """SELECT 1 FROM indicator_values a JOIN indicator_values b
        ON a.indicator_id=b.indicator_id AND a.period=b.period AND a.source_id=b.source_id
        WHERE a.geo_code=%s AND b.geo_code=%s LIMIT 1""",
        (old, new),
    ).fetchone()
    if collision:
        raise ValueError(f"Trùng chỉ tiêu/nguồn/kỳ khi chuyển {old} → {new}.")
    if conn.execute("SELECT 1 FROM indicator_values WHERE geo_code=%s LIMIT 1", (old,)).fetchone():
        comparison = conn.execute(
            """SELECT ST_Equals(a.geom,b.geom) FROM admin_units a,admin_units b
            WHERE a.geo_code=%s AND b.geo_code=%s""",
            (old, new),
        ).fetchone()
        if not comparison or not comparison[0]:
            raise ValueError(f"{old}: chỉ tiêu thuộc hình cũ khác hình mới; không tự chuyển.")
    conn.execute("UPDATE indicator_values SET geo_code=%s WHERE geo_code=%s", (new, old))
    conn.execute("DELETE FROM admin_units WHERE geo_code=%s", (old,))
    return True
