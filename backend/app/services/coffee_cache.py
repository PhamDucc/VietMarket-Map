import json
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException

from pipelines.load.common import DATA_DIR


@lru_cache(maxsize=1)
def load(path: Path, mtime: int, size: int):
    return json.loads(path.read_text("utf8"))


def snapshot():
    path = DATA_DIR / "processed/coffee.json"
    try:
        s = path.stat()
        return load(path, s.st_mtime_ns, s.st_size)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "Chưa có gói phân tích cà phê hợp lệ.") from exc
