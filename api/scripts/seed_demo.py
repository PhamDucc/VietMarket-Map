"""Dữ liệu DEMO để thử giao diện khi chưa nạp được OSM. Toàn bộ là số ngẫu nhiên, KHÔNG phải dữ liệu thật.
Giao diện sẽ hiện banner đỏ khi còn dữ liệu demo."""
import os
import random

from .common import clear_source, connect, ensure_sources, refresh


def main():
    s, w, n, e = [float(x) for x in os.getenv("BBOX", "20.93,105.72,21.06,105.88").split(",")]
    rnd = random.Random(42)
    conn = connect()
    ensure_sources(conn, ["demo"])
    clear_source(conn, "demo")
    cols, rows = 4, 3
    dx, dy = (e - w) / cols, (n - s) / rows
    cats = ["cafe"] * 6 + ["education"] + ["office"] * 2 + ["transit"] * 3
    with conn.cursor() as cur:
        for i in range(cols):
            for j in range(rows):
                x0, y0 = w + i * dx, s + j * dy
                code = f"DEMO-{i}{j}"
                wkt = (f"MULTIPOLYGON((({x0} {y0},{x0+dx} {y0},{x0+dx} {y0+dy},{x0} {y0+dy},{x0} {y0})))")
                cur.execute("""INSERT INTO admin_units (geo_code,name,level,geography_version,source_id,geom)
                               VALUES (%s,%s,'demo','DEMO','demo',ST_SetSRID(ST_GeomFromText(%s),4326))""",
                            (code, f"Khu demo {chr(65+i)}{j+1}", wkt))
                cur.execute("""INSERT INTO indicator_values (indicator_id,geo_code,period,value,unit,source_id,observation_status)
                               VALUES ('population',%s,'demo',%s,'người','demo','demo')""",
                            (code, rnd.randint(8000, 45000)))
                for k in range(rnd.randint(25, 90)):
                    cur.execute("""INSERT INTO pois (osm_id,name,category,geom,source_id)
                                   VALUES (%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326),'demo')""",
                                (f"demo/{code}/{k}", f"Điểm demo {code}-{k}", rnd.choice(cats),
                                 x0 + rnd.random() * dx, y0 + rnd.random() * dy))
    conn.commit()
    refresh(conn)
    print("Đã nạp dữ liệu DEMO (12 khu). Nhớ nạp dữ liệu thật bằng scripts.load_osm trước khi chụp ảnh nộp báo cáo.")


if __name__ == "__main__":
    main()
