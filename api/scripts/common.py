import os
import psycopg

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vmm:vmm@db:5432/vmm")

SOURCES = {
    "osm_boundaries": dict(
        name="OpenStreetMap - ranh giới hành chính", url="https://www.openstreetmap.org",
        license="ODbL 1.0 (ghi nguồn © OpenStreetMap contributors)", geo_level="xã/phường",
        note="Ranh giới do cộng đồng vẽ, có thể chưa khớp ranh giới sau sắp xếp 2025; cần đối chiếu mã hành chính chính thức."),
    "osm_pois": dict(
        name="OpenStreetMap - điểm quan tâm (quán cà phê, trường, văn phòng, giao thông)",
        url="https://www.openstreetmap.org", license="ODbL 1.0 (ghi nguồn © OpenStreetMap contributors)",
        geo_level="điểm", note="Có thể thiếu cửa hàng chưa được nhập lên bản đồ; chưa xác minh thực địa."),
    "pop_manual": dict(
        name="Dân số nhập tay từ nguồn công bố (ghi rõ nguồn trong file CSV)", url=None,
        license="Tùy nguồn gốc - nhóm tự kiểm tra", geo_level="xã/phường (tùy nguồn)",
        note="Chỉ dùng đến cấp địa lý mà nguồn công bố."),
    "worldpop": dict(
        name="WorldPop - dân số lưới 100 m (Global2 R2025A, constrained), tổng hợp theo ranh giới xã/phường",
        url="https://hub.worldpop.org/project/categories?id=3",
        license="CC BY 4.0 (ghi nguồn WorldPop, University of Southampton)", geo_level="lưới 100 m -> xã/phường",
        note="Ước tính từ mô hình, không phải số kiểm đếm. Sai số lớn hơn ở phường nhỏ; ranh giới dùng để cộng là ranh giới OSM."),
    "demo": dict(
        name="DỮ LIỆU DEMO - sinh ngẫu nhiên, không phải số thật", url=None,
        license="Không áp dụng", geo_level="lưới demo",
        note="Chỉ để thử giao diện. Xóa khi nạp dữ liệu thật."),
}


def connect():
    return psycopg.connect(DATABASE_URL, autocommit=False)


def ensure_sources(conn, ids):
    with conn.cursor() as cur:
        for sid in ids:
            s = SOURCES[sid]
            cur.execute(
                """INSERT INTO sources (source_id, name, url, license, geo_level, note, updated_at)
                   VALUES (%s,%s,%s,%s,%s,%s,CURRENT_DATE)
                   ON CONFLICT (source_id) DO UPDATE SET name=EXCLUDED.name, url=EXCLUDED.url,
                     license=EXCLUDED.license, geo_level=EXCLUDED.geo_level, note=EXCLUDED.note,
                     updated_at=CURRENT_DATE""",
                (sid, s["name"], s["url"], s["license"], s["geo_level"], s["note"]))


def clear_source(conn, source_id):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM indicator_values WHERE source_id=%s", (source_id,))
        cur.execute("DELETE FROM pois WHERE source_id=%s", (source_id,))
        cur.execute("DELETE FROM admin_units WHERE source_id=%s", (source_id,))


def refresh(conn):
    with conn.cursor() as cur:
        cur.execute("REFRESH MATERIALIZED VIEW area_stats")
    conn.commit()
    try:
        from app import cache
        cache.flush()
    except Exception:
        pass
