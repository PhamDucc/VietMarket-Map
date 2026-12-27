"""Tải điểm kinh doanh mở của Overture Maps cho khung Hà Nội, bỏ mọi thông tin liên hệ.

Chạy trong container tạm để không thêm thư viện vào backend (từ thư mục gốc dự án):
  docker run --rm -v "$PWD/data:/data" -v "$PWD/tools/business:/t:ro" python:3.12-slim \\
    sh -c "pip install -q overturemaps==2.2.0 duckdb && python /t/overture_fetch.py /data/raw/overture_hanoi.jsonl.gz"
Sau đó: docker compose exec backend python -m pipelines.open_market --apply
"""

import argparse
import gzip
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

BBOX = "105.27,20.55,106.03,21.40"
# Không chọn các cột phones, emails, socials, websites.
SQL = """
SELECT id, names."primary", addresses[1].freeform, confidence, taxonomy."primary", taxonomy.hierarchy,
       ST_X(geometry), ST_Y(geometry), operating_status,
       list_filter(sources, lambda s: s.property = '')[1].dataset,
       list_filter(sources, lambda s: s.property = '')[1].license,
       left(list_filter(sources, lambda s: s.property = '')[1].update_time, 10),
       brand.names."primary"
FROM read_parquet(?) WHERE names."primary" IS NOT NULL ORDER BY id
"""


def main() -> None:
    import duckdb

    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("target", type=Path)
    cli.add_argument("--parquet", type=Path, help="dùng tệp đã tải thay vì tải lại")
    args = cli.parse_args()
    with TemporaryDirectory() as tmp:
        source = args.parquet or Path(tmp) / "place.parquet"
        if not args.parquet:
            command = ["overturemaps", "download", "--bbox=" + BBOX, "-f", "geoparquet", "--type=place"]
            subprocess.run([*command, "-o", str(source)], check=True)
        db = duckdb.connect()
        db.sql("INSTALL spatial; LOAD spatial")
        rows = db.execute(SQL, [str(source)]).fetchall()
        part = args.target.with_suffix(".part")
        with gzip.open(part, "wt", encoding="utf8") as out:
            for row in rows:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
        part.replace(args.target)
    print(len(rows), "điểm trong khung Hà Nội")


if __name__ == "__main__":
    main()
