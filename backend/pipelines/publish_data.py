"""Gom các tệp backend đọc lúc chạy thành một gói để đưa lên kho riêng tư (Vercel Blob).

    python -m pipelines.publish_data                 # đủ như trên máy
    python -m pipelines.publish_data --cong-khai     # cho trang ai cũng xem được

Bản công khai bỏ danh bạ công ty và các lớp giá thuê, giá bán: nguồn của hai lớp giá chỉ cho dùng nội bộ,
phi thương mại hoặc chưa rõ quyền phân phối lại. Dữ liệu gốc trong data/ không bị sửa.

Gói nằm ở data/deploy/<phiên bản>/, mỗi tệp nén gzip, kèm manifest.json có mã SHA-256. Lệnh này không gửi
gì ra ngoài: tải lên bằng Vercel CLI theo docs/deploy-vercel.md. Phiên bản tính từ nội dung, nên dữ liệu
đổi thì ra thư mục mới và bản đang chạy không bị ảnh hưởng.
"""

import argparse
import gzip
import hashlib
import io
import json
import shutil
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

from app.services.outlet_pressure import pressure
from pipelines.load.common import DATA_DIR

REQUIRED = (
    "processed/market_expansion.sqlite",
    "processed/outlets.sqlite",
    "processed/company_coverage.sqlite",
    "processed/coffee.json",
    "processed/alley_audit.json",
    "raw/hanoi_network.npz",
    "raw/hanoi_osm.json",
    "raw/hn_126_danso_2025.geojson",
    "exports/hanoi/ten_cu_tham_khao.csv",
    "exports/hanoi/Loi_vao_ngo.geojson",
    "exports/hanoi/ward_crosswalk.json",
    "exports/hanoi/lane_audit.csv",
)
OPTIONAL = (
    "processed/coffee_grid.json",
    "processed/cafe_evidence.json",
    "exports/hanoi/registry_delta.json",
    "exports/hanoi/company_guides.jsonl.gz",
)
# Tệp chỉ phục vụ danh bạ công ty; thiếu thì trang ẩn lớp tương ứng
DIRECTORY = {
    "processed/company_coverage.sqlite",
    "exports/hanoi/Loi_vao_ngo.geojson",
    "exports/hanoi/lane_audit.csv",
    "exports/hanoi/registry_delta.json",
    "exports/hanoi/company_guides.jsonl.gz",
}


def _drop_prices(db: sqlite3.Connection, stats: dict[str, Any]) -> None:
    db.execute("DELETE FROM records WHERE layer IN ('rent','sale')")
    stats["layers"] = [x for x in stats["layers"] if x["key"] not in ("rent", "sale")]
    stats["total"], stats["points"] = db.execute("SELECT count(*),count(lon) FROM records").fetchone()
    kept = {row[0] for row in db.execute("SELECT DISTINCT source FROM records")}
    stats["sources"] = [x for x in stats["sources"] if x[0] in kept]


def _drop_directory(db: sqlite3.Connection, stats: dict[str, Any]) -> None:
    db.execute("DELETE FROM records WHERE layer IN ('base','additional')")
    # Hai bảng này ghi mã hồ sơ công ty được gộp hoặc nghi trùng
    db.execute("DELETE FROM aliases")
    db.execute("DELETE FROM suggestions")
    total, points, positions = db.execute(
        "SELECT count(*),count(lon),(SELECT count(*) FROM (SELECT DISTINCT lon,lat FROM records)) FROM records"
    ).fetchone()
    if points != total:
        raise SystemExit("Điểm gộp có dòng thiếu tọa độ.")
    counts = {(w, s): n for w, s, n in db.execute("SELECT ward,sector,count(*) FROM records GROUP BY 1,2")}
    for w in stats["wards"]:
        for sector in ("food", "retail", "business"):
            w[sector] = counts.get((w["code"], sector), 0)
    stats["wards"] = pressure(stats["wards"])
    sectors: dict[str, int] = {}
    for (_, sector), n in counts.items():
        sectors[sector] = sectors.get(sector, 0) + n
    stats.update(total=total, inputs=total, positions=positions, sectors=sectors)
    stats.update(merged=0, unmapped=0, excluded_repeats=0, candidates=0)


PUBLIC: dict[str, Callable[[sqlite3.Connection, dict[str, Any]], None]] = {
    "processed/market_expansion.sqlite": _drop_prices,
    "processed/outlets.sqlite": _drop_directory,
}


def reduced(source: Path, target: Path, edit: Callable[[sqlite3.Connection, dict[str, Any]], None]) -> Path:
    """Bản sao SQLite đã bỏ phần không công khai và sửa lại số tổng hợp."""
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    with closing(sqlite3.connect(target)) as db:
        stats = json.loads(db.execute("SELECT payload FROM stats").fetchone()[0])
        edit(db, stats)
        db.execute("UPDATE stats SET payload=?", (json.dumps(stats, ensure_ascii=False),))
        db.commit()
        db.execute("VACUUM")  # DELETE còn để lại nội dung cũ trong tệp
    return target


def pack(source: Path, target: Path) -> dict[str, int | str]:
    digest, size = hashlib.sha256(), 0
    target.parent.mkdir(parents=True, exist_ok=True)
    with (
        source.open("rb") as src,
        target.open("wb") as raw,
        gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=6, mtime=0) as out,
    ):
        while chunk := src.read(1 << 20):
            digest.update(chunk)
            size += len(chunk)
            out.write(chunk)
    return {"sha256": digest.hexdigest(), "size": size, "gzip": target.stat().st_size}


def build(root: Path = DATA_DIR, public: bool = False) -> tuple[Path, dict[str, dict[str, int | str]]]:
    missing = [name for name in REQUIRED if not (root / name).is_file()]
    if missing:
        raise SystemExit("Thiếu tệp trong data/: " + ", ".join(missing))
    # SQLite đang có phần ghi dở (-wal) thì sao chép tệp chính sẽ thiếu dữ liệu
    busy = [n for n in REQUIRED if (w := root / (n + "-wal")).is_file() and w.stat().st_size]
    if busy:
        raise SystemExit("Đang có tiến trình ghi vào: " + ", ".join(busy))
    work = root / "deploy" / "dang-tao"
    shutil.rmtree(work, ignore_errors=True)
    names = [*REQUIRED, *(n for n in OPTIONAL if (root / n).is_file())]
    if public:
        names = [n for n in names if n not in DIRECTORY]
    files = {}
    for name in names:
        source = root / name
        if public and name in PUBLIC:
            source = reduced(source, work / "tam.sqlite", PUBLIC[name])
        files[name] = pack(source, work / (name + ".gz"))
    (work / "tam.sqlite").unlink(missing_ok=True)
    text = json.dumps({"files": files}, ensure_ascii=False, indent=1, sort_keys=True)
    (work / "manifest.json").write_text(text, "utf8")
    target = root / "deploy" / hashlib.sha256(text.encode()).hexdigest()[:12]
    if target.exists():  # cùng nội dung, đã tạo trước đó
        shutil.rmtree(work)
    else:
        work.rename(target)
    return target, files


def main() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Tạo gói dữ liệu để tải lên kho riêng tư")
    parser.add_argument("--cong-khai", action="store_true", help="bỏ danh bạ công ty và giá thuê, giá bán")
    public = parser.parse_args().cong_khai
    target, files = build(public=public)
    for name, info in files.items():
        print(f"{int(info['gzip']) / 1e6:6.1f} MB  {name}")
    print(f"Tổng {sum(int(i['gzip']) for i in files.values()) / 1e6:.1f} MB đã nén, {len(files)} tệp")
    print("Phiên bản:", target.name, "(công khai)" if public else "(đủ, có danh bạ công ty)")


if __name__ == "__main__":
    main()
