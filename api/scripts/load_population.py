"""Nạp dân số từ CSV đã điền: python -m scripts.load_population /data/population_template.csv [--status observed|modeled]
Chỉ dùng số từ nguồn công bố thật; ghi nguồn vào cột source_note."""
import argparse
import csv

from .common import connect, ensure_sources, refresh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path", nargs="?", default="/data/population_template.csv")
    ap.add_argument("--status", default="observed", choices=["observed", "modeled"])
    a = ap.parse_args()
    conn = connect()
    ensure_sources(conn, ["pop_manual"])
    ok = skipped = 0
    with conn.cursor() as cur, open(a.csv_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            raw = (row.get("population") or "").replace(",", "").replace(".", "").strip()
            if not raw:
                skipped += 1
                continue
            code = row.get("geo_code")
            cur.execute("SELECT geo_code FROM admin_units WHERE geo_code=%s", (code,))
            hit = cur.fetchone()
            if not hit:
                cur.execute("SELECT geo_code FROM admin_units WHERE unaccent(lower(name))=unaccent(lower(%s))",
                            (row.get("name", ""),))
                hit = cur.fetchone()
            if not hit:
                print("Không khớp địa bàn:", row)
                skipped += 1
                continue
            cur.execute("""INSERT INTO indicator_values
                           (indicator_id,geo_code,period,value,unit,source_id,observation_status,quality_flag)
                           VALUES ('population',%s,%s,%s,'người','pop_manual',%s,%s)
                           ON CONFLICT (indicator_id,geo_code,period,source_id)
                           DO UPDATE SET value=EXCLUDED.value, observation_status=EXCLUDED.observation_status,
                                         quality_flag=EXCLUDED.quality_flag""",
                        (hit[0], row.get("period") or "n/a", int(raw), a.status, row.get("source_note") or None))
            ok += 1
    conn.commit()
    refresh(conn)
    print(f"Đã nạp {ok} dòng, bỏ qua {skipped} dòng.")


if __name__ == "__main__":
    main()
