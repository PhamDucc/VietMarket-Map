"""Đọc catalog trích thủ công đã kiểm tra; không tự suy số liệu bằng OCR."""

import hashlib
import json
from pathlib import Path
from typing import Any

CATALOG = Path(__file__).resolve().parents[1] / "catalogs/market_reports_qandme_2026.json"


def read(catalog: Path, raw_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    data = json.loads(catalog.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Catalog báo cáo phải là một object JSON.")
    raw_name = data.get("raw_file")
    if not isinstance(raw_name, str) or Path(raw_name).name != raw_name:
        raise ValueError("raw_file phải là tên tệp trong thư mục nguồn.")
    path = (raw_dir / raw_name).resolve()
    if not path.is_relative_to(raw_dir.resolve()):
        raise ValueError("Tệp nguồn nằm ngoài thư mục raw đã chọn.")
    with path.open("rb") as stream:
        if stream.read(5) != b"%PDF-":
            raise ValueError("Tệp nguồn không có định dạng PDF.")
        stream.seek(0)
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    if checksum != data.get("sha256"):
        raise ValueError("PDF khác bản đã đối soát; kiểm tra lại catalog trước khi nhập.")
    return data, {
        "raw_file": raw_name,
        "raw_sha256": checksum,
        "catalog_file": catalog.name,
        "catalog_sha256": hashlib.sha256(catalog.read_bytes()).hexdigest(),
    }
