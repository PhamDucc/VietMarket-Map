"""Kiểm tra thực địa 30 quán cà phê ở phường Cầu Giấy.

  python -m pipelines.field_check form            tạo phiếu Excel để in hoặc điền trên điện thoại
  python -m pipelines.field_check load [--apply]  đọc phiếu đã điền; --apply mới ghi database

Mẫu gồm 15 quán từ OpenStreetMap và 15 quán từ Overture, chọn ngẫu nhiên với hạt giống cố định nên
chạy lại ra cùng danh sách. Kết quả tính riêng cho từng nguồn, không gộp thành một tỷ lệ chung.
"""

import argparse
import json
import random
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path
from typing import Any

import psycopg

from pipelines.field_forms import FOLDER, Column, FormError, day, no_contact, read, write
from pipelines.load import common
from pipelines.location_match import meters

WARD = "00166"
SEED = 20261227
PER_SOURCE = 15
SOURCES = {"osm": "OpenStreetMap", "market": "Overture Maps"}
OPEN, MOVED, CLOSED, MISSING = "Còn mở - đúng chỗ", "Còn mở - sai chỗ", "Đã đóng", "Không tìm thấy"
WRONG = "Không phải quán cà phê"
RESULTS = (OPEN, MOVED, CLOSED, MISSING, WRONG)
FORM = FOLDER / "phieu_30_quan_cau_giay.xlsx"
COLUMNS: list[Column] = [
    ("STT", 5, None),
    ("Nhóm", 7, None),
    ("Tên trong dữ liệu", 28, None),
    ("Địa chỉ hoặc đường gần nhất", 30, None),
    ("Bản đồ", 11, None),
    ("Ngày kiểm tra", 12, None),
    ("Kết quả", 18, RESULTS),
    ("Tên trên biển hiệu", 22, None),
    ("Bán mang đi", 10, ("Có", "Không")),
    ("Ghi chú", 26, None),
    ("Nguồn", 14, None),
    ("Mã", 42, None),
]
GUIDE = [
    "KIỂM TRA THỰC ĐỊA 30 QUÁN CÀ PHÊ, PHƯỜNG CẦU GIẤY",
    "Mục đích: đo xem dữ liệu mở đúng đến đâu. Đây không phải khảo sát khách hàng, không cần hỏi ai.",
    "1. Chia hai nhóm theo cột Nhóm. Các quán đã xếp theo thứ tự gần nhau để đi bộ hoặc xe máy.",
    "2. Bấm 'Mở bản đồ' để tới vị trí. Tìm trong khoảng 50 m quanh điểm đó.",
    f"3. Kết quả: '{OPEN}' khi thấy quán trong 50 m; '{MOVED}' khi quán ở xa hơn; "
    f"'{CLOSED}' khi có dấu hiệu nghỉ hẳn; '{MISSING}' khi không thấy quán; '{WRONG}' khi nơi đó bán thứ khác.",
    "4. Quán tạm đóng cửa lúc đi thì ghi 'tạm đóng' ở Ghi chú và quay lại giờ khác, chưa chọn 'Đã đóng'.",
    "5. Chụp ảnh mặt tiền từ nơi công cộng, đặt tên theo STT (01.jpg). Tránh chụp rõ mặt người.",
    "6. Điền đủ Ngày kiểm tra (dd/mm/yyyy) và Kết quả. Không ghi tên hay số điện thoại của ai.",
    "7. Không sửa cột Nguồn, cột Mã và hàng tiêu đề. Quán chưa đi thì để trống, không đoán.",
]


def route(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Xếp từ điểm phía tây, mỗi bước tới điểm gần nhất chưa đi (đường chim bay)."""
    left = sorted(points, key=lambda p: (p["x"], p["id"]))
    path = left[:1]
    left = left[1:]
    while left:
        here = path[-1]
        near = min(left, key=lambda p: (meters((here["x"], here["y"]), (p["x"], p["y"])), p["id"]))
        left.remove(near)
        path.append(near)
    return path


def sample(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pick = random.Random(SEED)
    chosen = []
    for source in SOURCES:
        named = sorted((p for p in points if p["source"] == source and p["name"]), key=lambda p: p["id"])
        if len(named) < PER_SOURCE:
            raise SystemExit(f"Không đủ quán có tên từ {SOURCES[source]}.")
        chosen += pick.sample(named, PER_SOURCE)
    return route(chosen)


def places(root: Path, conn: psycopg.Connection, points: list[dict[str, Any]]) -> dict[str, str]:
    """Địa chỉ của nguồn; không có thì ghi tên đường gần nhất trong OSM."""
    with closing(
        sqlite3.connect(
            (root / "processed/market_expansion.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        known = {
            p["id"]: row[0]
            for p in points
            if (row := db.execute("SELECT address FROM records WHERE id=?", (p["id"],)).fetchone()) and row[0]
        }
    for p in points:
        if p["id"] not in known:
            hit = conn.execute(
                """SELECT name FROM road_segments WHERE name<>''
                   AND ST_DWithin(geom::geography,ST_SetSRID(ST_Point(%s,%s),4326)::geography,150)
                   ORDER BY geom <-> ST_SetSRID(ST_Point(%s,%s),4326) LIMIT 1""",
                (p["x"], p["y"], p["x"], p["y"]),
            ).fetchone()
            known[p["id"]] = f"Gần {hit[0]}" if hit else "Xem bản đồ"
    return known


def form(root: Path = common.DATA_DIR, target: Path = FORM) -> int:
    points = json.loads((root / "processed/coffee.json").read_text("utf8"))["points"][WARD]
    chosen = sample(points)
    with common.connect() as conn:
        address = places(root, conn, chosen)
    rows = []
    for i, p in enumerate(chosen, 1):
        url = f"https://www.openstreetmap.org/?mlat={p['y']:.6f}&mlon={p['x']:.6f}#map=19/{p['y']:.6f}/{p['x']:.6f}"
        link = f'=HYPERLINK("{url}","Mở bản đồ")'
        group = 1 if i <= len(chosen) / 2 else 2
        name = "'" + p["name"] if p["name"].startswith(("=", "+", "-", "@")) else p["name"]
        rows.append(
            [
                i,
                group,
                name,
                address[p["id"]],
                link,
                None,
                None,
                None,
                None,
                None,
                SOURCES[p["source"]],
                p["id"],
            ]
        )
    write(target, "Kiểm tra 30 quán cà phê, phường Cầu Giấy", COLUMNS, rows, 0, GUIDE)
    return len(rows)


def check(rows: list[tuple[int, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Các quán đã đi, mỗi quán một dòng. Sai chỗ nào thì nêu hết rồi dừng."""
    done, errors, seen = [], [], set()
    for line, row in rows:
        try:
            if row["Nguồn"] not in SOURCES.values() or not row["Mã"] or row["Mã"] in seen:
                raise ValueError("Nguồn hoặc Mã bị sửa, thiếu hay trùng")
            seen.add(row["Mã"])
            if not row["Kết quả"] and not row["Ngày kiểm tra"]:
                continue
            if row["Kết quả"] not in RESULTS:
                raise ValueError("Kết quả phải chọn trong danh sách")
            if row["Bán mang đi"] not in (None, "", "Có", "Không"):
                raise ValueError("Bán mang đi chỉ ghi Có hoặc Không")
            no_contact(row["Tên trên biển hiệu"], row["Ghi chú"])
            done.append(
                dict(
                    id=row["Mã"],
                    source=row["Nguồn"],
                    result=row["Kết quả"],
                    checked_on=day(row["Ngày kiểm tra"]).isoformat(),
                    takeaway=row["Bán mang đi"] or None,
                )
            )
        except ValueError as exc:
            errors.append(f"Dòng {line}: {exc}")
    if errors:
        raise FormError("Chưa ghi gì.\n" + "\n".join(errors))
    return done


def summarize(done: list[dict[str, Any]], rows: list[tuple[int, dict[str, Any]]]) -> dict[str, Any]:
    return {
        s: dict(
            sample=sum(r["Nguồn"] == s for _, r in rows),
            checked=sum(r["source"] == s for r in done),
            results=dict(Counter(r["result"] for r in done if r["source"] == s)),
        )
        for s in SOURCES.values()
    }


def load(path: Path, root: Path = common.DATA_DIR, *, apply: bool = False) -> dict[str, Any]:
    rows = read(path, COLUMNS)
    done = check(rows)
    report = dict(ward=WARD, seed=SEED, summary=summarize(done, rows), rows=done)
    if apply and done:
        osm = [(r["result"] == OPEN, r["checked_on"], r["id"]) for r in done if r["source"] == SOURCES["osm"]]
        with common.connect() as conn:
            for row in osm:
                # Chỉ điểm OSM nằm trong bảng pois; quán đã đóng vẫn giữ lại, chỉ không được đánh dấu xác minh.
                hit = conn.execute("UPDATE pois SET verified=%s,observed_at=%s WHERE osm_id=%s", row)
                if hit.rowcount != 1:
                    raise FormError(f"Chưa ghi gì. Không tìm thấy điểm {row[2]} trong database.")
            common.refresh(conn)
        target = root / "processed/field_check.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf8")
    return report


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("action", choices=("form", "load"))
    cli.add_argument("--file", type=Path, default=FORM)
    cli.add_argument("--apply", action="store_true")
    args = cli.parse_args()
    if args.action == "form":
        print("Đã tạo phiếu", form(target=args.file), "quán:", args.file)
        return
    report = load(args.file, apply=args.apply)
    for name, part in report["summary"].items():
        print(f"{name}: đã đi {part['checked']}/{part['sample']} quán", part["results"])
    print("Đã ghi." if args.apply and report["rows"] else "Chưa ghi gì (thêm --apply để ghi).")


if __name__ == "__main__":
    main()
