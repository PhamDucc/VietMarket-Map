"""Nạp dân số 34 tỉnh và cả nước từ bảng của Cục Thống kê (tệp xlsx tải tay). Không chia xuống xã/phường."""

import argparse
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from app.services.expansion import fold
from pipelines.load.common import DATA_DIR, connect

SOURCE = "nso_province_2025"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NOTE = "Dân số trung bình; tệp xuất không ghi là số sơ bộ hay chính thức"


def read(path: Path) -> tuple[str, dict[str, int]]:
    """(năm, {tên không dấu: số người}). Bảng gốc tính bằng nghìn người."""
    with zipfile.ZipFile(path) as z:
        strings = ["".join(s.itertext()) for s in ElementTree.fromstring(z.read("xl/sharedStrings.xml"))]
        sheet = next(n for n in z.namelist() if n.startswith("xl/worksheets/") and n.endswith(".xml"))
        rows = []
        for row in ElementTree.fromstring(z.read(sheet)).iter(NS + "row"):
            cells = [(c.get("t"), v.text or "") for c in row if (v := c.find(NS + "v")) is not None]
            rows.append([strings[int(v)] if t == "s" else v for t, v in cells])
    period = next(r[0] for r in rows if r and re.fullmatch(r"20\d\d", r[0]))
    if not any("Nghìn người" in cell for r in rows for cell in r):
        raise ValueError("Bảng không ghi đơn vị nghìn người")
    return period, {fold(r[0]): round(float(r[1]) * 1000) for r in rows if len(r) == 2}


def key(name: str) -> str:
    return re.sub(r"^(tinh|thanh pho|tp\.?) ", "", fold(name))


def match(units: list[tuple[str, str]], table: dict[str, int]) -> list[tuple[str, int]]:
    values = {key(name): n for name, n in table.items()}
    rows = [(code, values["ca nuoc" if code == "VN" else key(name)]) for code, name in units]
    total = sum(n for code, n in rows if code != "VN")
    if len(rows) != 35 or abs(total - values["ca nuoc"]) > 1000:
        raise ValueError("Tổng 34 tỉnh không khớp số cả nước")
    return rows


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--apply", action="store_true", help="ghi database; mặc định chỉ kiểm tra")
    args = cli.parse_args()
    period, table = read(DATA_DIR / "raw/population/dan_so_34_tinh_2025.xlsx")
    with connect() as conn:
        units = conn.execute(
            "SELECT geo_code,name FROM admin_units WHERE level IN ('tinh','quoc_gia') ORDER BY geo_code"
        ).fetchall()
        rows = match(units, table)
        if args.apply:
            conn.execute(
                """INSERT INTO sources(source_id,name,url,license,geo_level,note)
                VALUES (%s,'Cục Thống kê: dân số trung bình theo địa phương',
                        'https://www.nso.gov.vn/so-lieu-thong-ke/','Số liệu công bố, dẫn nguồn','tinh',%s)
                ON CONFLICT (source_id) DO UPDATE SET note=EXCLUDED.note""",
                (SOURCE, NOTE),
            )
            with conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO indicator_values(indicator_id,geo_code,geography_version,period,value,unit,
                                                    source_id,observation_status,quality_flag)
                    VALUES ('population',%s,'VN-2025',%s,%s,'người',%s,'reference',%s)
                    ON CONFLICT (indicator_id,geo_code,period,source_id) DO UPDATE SET value=EXCLUDED.value""",
                    [(code, period, n, SOURCE, NOTE) for code, n in rows],
                )
    print(("Đã nạp" if args.apply else "Kiểm tra đạt"), len(rows), "dòng, kỳ", period)


if __name__ == "__main__":
    main()
