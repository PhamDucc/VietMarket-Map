"""Tạo lại database test: xóa sạch, chạy migration rồi nạp dữ liệu mẫu tổng hợp.

Dùng trong conftest và trong CI của frontend (cần một backend có sẵn dữ liệu mẫu):
  TEST_DATABASE_URL=postgresql://vmm:vmm@localhost:5433/vmm_test python -m tests.seed
CẢNH BÁO: xóa toàn bộ dữ liệu trong database được chỉ định.
"""

import json
import os
import sys
from pathlib import Path

import psycopg
from argon2 import PasswordHasher

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = Path(__file__).resolve().parent / "fixtures" / "test_areas.geojson"
# Tài khoản chỉ có trong database test; frontend/tests/conftest.py dùng cùng giá trị
TEST_PASSWORD = "mat-khau-thu-nghiem"
TEST_USERS = {"free@example.test": None, "pro@example.test": "pro"}


def registration(email: str) -> dict[str, object]:
    return {
        "email": email,
        "password": TEST_PASSWORD,
        "terms": True,
        "consent": True,
        "policy_version": "2026-12-27",
    }


def migrate(url: str) -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def seed(url: str) -> None:
    fc = json.loads(SAMPLE.read_text(encoding="utf-8"))
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute("""INSERT INTO sources (source_id, name, license, geo_level)
                       VALUES ('test', 'Dữ liệu mẫu tổng hợp cho test', 'Không áp dụng', 'mẫu')""")
        for f in fc["features"]:
            p, g = f["properties"], json.dumps(f["geometry"])
            if p["kind"] == "area":
                cur.execute(
                    """INSERT INTO admin_units (geo_code, name, level, geography_version, source_id, geom)
                               VALUES (%s, %s, 'xa_phuong', 'TEST', 'test',
                                       ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)))""",
                    (p["geo_code"], p["name"], g),
                )
                if p["population"] is not None:
                    cur.execute(
                        """INSERT INTO indicator_values (indicator_id, geo_code, period, value, unit,
                                       source_id, observation_status)
                                   VALUES ('population', %s, '2025', %s, 'người', 'test', %s)""",
                        (p["geo_code"], p["population"], p["pop_status"]),
                    )
            else:
                cur.execute(
                    """INSERT INTO pois (osm_id, name, category, geom, source_id, verified)
                               VALUES (%s, %s, %s, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326), 'test', %s)""",
                    (p["osm_id"], p["name"], p["category"], g, p["verified"]),
                )
        for email, plan in TEST_USERS.items():
            row = cur.execute(
                "INSERT INTO users(email, password_hash, consent_at) VALUES (%s, %s, now()) RETURNING id",
                (email, PasswordHasher().hash(TEST_PASSWORD)),
            ).fetchone()
            if plan and row:
                cur.execute(
                    """INSERT INTO subscriptions(user_id, plan, source, starts_at, ends_at)
                       VALUES (%s, %s, 'grant', now(), now() + interval '30 days')""",
                    (row[0], plan),
                )
        cur.execute("REFRESH MATERIALIZED VIEW area_stats")


def reset(url: str) -> None:
    migrate(url)
    seed(url)


if __name__ == "__main__":
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        sys.exit("Chưa đặt TEST_DATABASE_URL")
    reset(url)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  # console Windows dùng cp125x
    print("Đã tạo lại database test và nạp dữ liệu mẫu.")
