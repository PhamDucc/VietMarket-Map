"""Kết nối cơ sở dữ liệu và bảng nguồn dữ liệu dùng chung cho mọi pipeline."""

import os
from pathlib import Path

import psycopg

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vmm:vmm@localhost:5433/vmm")
# Mặc định là thư mục data/ ở gốc repo (cạnh backend/); trong Docker đặt DATA_DIR=/data
DATA_DIR = Path(os.getenv("DATA_DIR") or Path(__file__).resolve().parents[3] / "data")
RAW_DIR = DATA_DIR / "raw"

SOURCES: dict[str, dict[str, str | None]] = {
    "osm_roads": dict(
        name="OpenStreetMap - đường chính",
        url="https://www.openstreetmap.org",
        license="ODbL 1.0 (© OpenStreetMap contributors)",
        geo_level="tuyến",
        note="primary/secondary/tertiary và nhánh _link; độ phủ theo từng đợt tải.",
    ),
    "osm_boundaries": dict(
        name="OpenStreetMap - ranh giới hành chính",
        url="https://www.openstreetmap.org",
        license="ODbL 1.0 (ghi nguồn © OpenStreetMap contributors)",
        geo_level="xã/phường",
        note="Ranh giới do cộng đồng vẽ, có thể chưa khớp ranh giới sau sắp xếp 2025; cần đối chiếu mã hành chính chính thức.",
    ),
    "osm_pois": dict(
        name="OpenStreetMap - điểm quan tâm (quán cà phê, trường, văn phòng, giao thông)",
        url="https://www.openstreetmap.org",
        license="ODbL 1.0 (ghi nguồn © OpenStreetMap contributors)",
        geo_level="điểm",
        note="Có thể thiếu cửa hàng chưa được nhập lên bản đồ; chưa xác minh thực địa.",
    ),
    "pop_manual": dict(
        name="Dân số nhập tay từ nguồn công bố (ghi rõ nguồn trong file CSV)",
        url=None,
        license="Tùy nguồn gốc - nhóm tự kiểm tra",
        geo_level="xã/phường (tùy nguồn)",
        note="Chỉ dùng đến cấp địa lý mà nguồn công bố.",
    ),
    "worldpop": dict(
        name="WorldPop - dân số lưới 100 m (Global2 R2025A, constrained), tổng hợp theo ranh giới xã/phường",
        url="https://hub.worldpop.org/project/categories?id=3",
        license="CC BY 4.0 (ghi nguồn WorldPop, University of Southampton)",
        geo_level="lưới 100 m -> xã/phường",
        note="Ước tính từ mô hình, không phải số kiểm đếm. Sai số lớn hơn ở phường nhỏ; ranh giới dùng để cộng là ranh giới OSM.",
    ),
    "demo": dict(
        name="DỮ LIỆU DEMO - sinh ngẫu nhiên, không phải số thật",
        url=None,
        license="Không áp dụng",
        geo_level="lưới demo",
        note="Chỉ để thử giao diện. Xóa khi nạp dữ liệu thật.",
    ),
}


def connect() -> psycopg.Connection:
    return psycopg.connect(DATABASE_URL, autocommit=False)


def ensure_sources(conn: psycopg.Connection, ids: list[str]) -> None:
    with conn.cursor() as cur:
        for sid in ids:
            s = SOURCES[sid]
            cur.execute(
                """INSERT INTO sources (source_id, name, url, license, geo_level, note, accessed_at)
                   VALUES (%s,%s,%s,%s,%s,%s,CURRENT_TIMESTAMP)
                   ON CONFLICT (source_id) DO UPDATE SET name=EXCLUDED.name, url=EXCLUDED.url,
                     license=EXCLUDED.license, geo_level=EXCLUDED.geo_level, note=EXCLUDED.note,
                     accessed_at=CURRENT_TIMESTAMP""",
                (sid, s["name"], s["url"], s["license"], s["geo_level"], s["note"]),
            )


def clear_source(conn: psycopg.Connection, source_id: str) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM indicator_values WHERE source_id=%s", (source_id,))
        cur.execute("DELETE FROM pois WHERE source_id=%s", (source_id,))
        cur.execute("DELETE FROM admin_units WHERE source_id=%s", (source_id,))


def refresh(conn: psycopg.Connection) -> None:
    """Làm mới thống kê điểm theo địa bàn sau mỗi lần nạp."""
    with conn.cursor() as cur:
        cur.execute("REFRESH MATERIALIZED VIEW area_stats")
    conn.commit()
