"""Gom các tệp backend đọc lúc chạy thành một gói để đưa lên kho riêng tư (Vercel Blob).

    python -m pipelines.publish_data

Gói nằm ở data/deploy/<phiên bản>/, mỗi tệp nén gzip, kèm manifest.json có mã SHA-256. Lệnh này không gửi
gì ra ngoài: tải lên bằng Vercel CLI theo docs/deploy-vercel.md. Phiên bản tính từ nội dung, nên dữ liệu
đổi thì ra thư mục mới và bản đang chạy không bị ảnh hưởng.
"""

import gzip
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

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
)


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


def build(root: Path = DATA_DIR) -> tuple[Path, dict[str, dict[str, int | str]]]:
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
    files = {name: pack(root / name, work / (name + ".gz")) for name in names}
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
    target, files = build()
    for name, info in files.items():
        print(f"{int(info['gzip']) / 1e6:6.1f} MB  {name}")
    print(f"Tổng {sum(int(i['gzip']) for i in files.values()) / 1e6:.1f} MB đã nén, {len(files)} tệp")
    print("Phiên bản:", target.name)


if __name__ == "__main__":
    main()
