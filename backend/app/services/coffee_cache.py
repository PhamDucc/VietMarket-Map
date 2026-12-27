import json
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException

from app.core.datafiles import ready
from pipelines.load.common import DATA_DIR


@lru_cache(maxsize=2)
def load(path: Path, mtime: int, size: int):
    return json.loads(path.read_text("utf8"))


def read(name: str):
    path = ready(DATA_DIR / "processed" / name)
    s = path.stat()
    return load(path, s.st_mtime_ns, s.st_size)


def snapshot():
    try:
        return read("coffee.json")
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "Chưa có gói phân tích cà phê hợp lệ.") from exc


def cross_check(code: str) -> dict | None:
    """Số quán có bằng chứng từ nguồn khác (pipelines.cafe_evidence); None khi máy chưa có tệp."""
    try:
        return read("cafe_evidence.json")["wards"].get(code)
    except (OSError, ValueError):
        return None


def grid_snapshot():
    """Lưới Cầu Giấy: lấy từ gói đầy đủ, máy chưa có gói thì dùng tệp do pipelines.coffee_grid dựng."""
    try:
        return snapshot()
    except HTTPException:
        try:
            return read("coffee_grid.json")
        except (OSError, ValueError) as exc:
            raise HTTPException(503, "Chưa có dữ liệu lưới Cầu Giấy.") from exc
