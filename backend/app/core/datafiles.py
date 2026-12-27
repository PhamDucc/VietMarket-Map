"""Tệp dữ liệu mà backend đọc lúc chạy (SQLite, JSON, mạng đường).

Trên máy và trong Docker, tệp nằm sẵn trong DATA_DIR. Trên Vercel không có thư mục data/: tệp nằm ở kho
riêng tư (Vercel Blob), chỉ tải về khi có yêu cầu cần tới, giải nén vào DATA_DIR rồi dùng như tệp thường.
Gói tải lên do pipelines.publish_data tạo, gồm manifest.json và từng tệp nén gzip.
"""

import hashlib
import logging
import zlib
from collections import defaultdict
from pathlib import Path
from threading import Lock
from typing import Any

import requests

from app.core.config import get_settings
from pipelines.load.common import DATA_DIR

log = logging.getLogger(__name__)
_manifest: dict[str, dict[str, Any]] | None = None
_locks: defaultdict[str, Lock] = defaultdict(Lock)


class DataStoreError(OSError):
    """Không tải được tệp từ kho. Là OSError để nơi đọc tệp xử lý như tệp không đọc được."""


def _get(name: str) -> requests.Response:
    s = get_settings()
    base = s.data_store_url.rstrip("/")
    token = s.blob_read_write_token.get_secret_value() if s.blob_read_write_token else ""
    if not base.startswith("https://") or not token:
        raise DataStoreError("Thiếu cấu hình kho dữ liệu.")
    try:
        # Không theo chuyển hướng: token chỉ gửi tới đúng địa chỉ đã cấu hình
        r = requests.get(
            f"{base}/{name}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=(10, 60),
            stream=True,
            allow_redirects=False,
        )
    except requests.RequestException as e:
        raise DataStoreError(f"Kho dữ liệu không phản hồi: {type(e).__name__}") from None
    if r.status_code != 200:
        r.close()
        raise DataStoreError(f"Kho dữ liệu trả mã {r.status_code} cho {name}")
    return r


def _listing() -> dict[str, dict[str, Any]]:
    global _manifest
    with _locks["manifest.json"]:
        if _manifest is None:
            try:
                with _get("manifest.json") as r:
                    _manifest = dict(r.json()["files"])
            except (requests.RequestException, ValueError, KeyError, TypeError) as e:
                raise DataStoreError(f"Danh sách tệp trong kho không hợp lệ: {type(e).__name__}") from None
        return _manifest


def _download(name: str, target: Path, sha256: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    digest, unzip = hashlib.sha256(), zlib.decompressobj(wbits=31)
    try:
        with _get(name + ".gz") as r, part.open("wb") as out:
            for chunk in r.iter_content(1 << 20):
                data = unzip.decompress(chunk)
                digest.update(data)
                out.write(data)
        if not unzip.eof or digest.hexdigest() != sha256:
            raise DataStoreError(f"Tệp {name} tải về không khớp mã kiểm tra")
        part.replace(target)
    except (requests.RequestException, zlib.error) as e:
        raise DataStoreError(f"Tải {name} bị gián đoạn: {type(e).__name__}") from None
    finally:
        part.unlink(missing_ok=True)


def ready(path: Path) -> Path:
    """Trả lại chính path, sau khi tải tệp về nếu máy chưa có và kho có tệp đó.

    Tệp không có cả ở hai nơi thì path vẫn không tồn tại, nơi gọi xử lý như trước.
    """
    if path.exists() or not get_settings().data_store_url or not path.is_relative_to(DATA_DIR):
        return path
    name = path.relative_to(DATA_DIR).as_posix()
    entry = _listing().get(name)
    if entry:
        with _locks[name]:
            if not path.exists():
                log.info("Tải %s từ kho dữ liệu", name)
                _download(name, path, str(entry["sha256"]))
    return path
