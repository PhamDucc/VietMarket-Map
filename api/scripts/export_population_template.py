"""Xuất file CSV danh sách xã/phường để điền dân số: data/population_template.csv"""
import csv

from .common import connect


def main():
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("SELECT geo_code, name FROM admin_units ORDER BY name")
        rows = cur.fetchall()
    path = "/data/population_template.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(["geo_code", "name", "population", "period", "source_note"])
        for code, name in rows:
            wr.writerow([code, name, "", "2024", ""])
    print(f"Đã ghi {len(rows)} dòng vào data/population_template.csv (mở bằng Excel, điền cột population/period/source_note)")


if __name__ == "__main__":
    main()
