"""Kiểm tra thống kê thứ cấp, giữ riêng kỳ/phạm vi/mẫu số của từng nghiên cứu."""

import datetime
import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

KEY = (
    "source_id",
    "source_version",
    "indicator_id",
    "segment",
    "period",
    "geography_scope",
    "population_scope",
)
UNITS = {"VND/lượt", "VND/khách/lượt", "người/nhóm", "món/lượt", "%"}


def text(data: dict[str, Any], field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Thiếu trường văn bản {field}.")
    return value.strip()


def positive_integer(value: Any, field: str) -> int | None:
    if value is not None and (type(value) is not int or value <= 0):
        raise ValueError(f"{field} cần số nguyên dương hoặc null.")
    return value


def normalize(data: dict[str, Any], provenance: dict[str, Any]) -> list[dict[str, Any]]:
    """Không chuyển thống kê thị trường thành phiếu, số khách hoặc D theo ô."""
    common = {
        field: text(data, field)
        for field in (
            "source_id",
            "source_version",
            "source_name",
            "source_url",
            "period",
            "geography_scope",
            "population_scope",
            "method",
            "limitations",
            "reviewed_at",
        )
    }
    if not re.fullmatch(r"[a-z][a-z0-9_-]{2,100}", common["source_id"]) or common["source_id"] == "demo":
        raise ValueError("source_id phải là mã nguồn thứ cấp riêng, không dùng demo.")
    url = urlsplit(common["source_url"])
    if url.scheme != "https" or not url.netloc or url.username or url.password:
        raise ValueError("Cần URL nguồn HTTPS công khai không chứa tài khoản.")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", common["period"]):
        raise ValueError("Kỳ nghiên cứu cần định dạng YYYY-MM.")
    datetime.date.fromisoformat(common["reviewed_at"])
    pages = positive_integer(data.get("page_count"), "page_count")
    if pages is None:
        raise ValueError("Cần tổng số trang của bản nguồn đã đối soát.")
    sample = positive_integer(data.get("study_sample_size"), "study_sample_size")
    if not isinstance(data.get("insights"), list) or not data["insights"]:
        raise ValueError("Danh sách chỉ tiêu thứ cấp rỗng hoặc sai cấu trúc.")
    shared_metadata = data.get("metadata", {})
    if not isinstance(shared_metadata, dict):
        raise ValueError("metadata cần object JSON.")
    rows, keys = [], set()
    for item in data["insights"]:
        if not isinstance(item, dict):
            raise ValueError("Mỗi chỉ tiêu cần một object JSON.")
        row: dict[str, Any] = {
            **common,
            **{f: text(item, f) for f in ("indicator_id", "indicator_name", "unit", "source_page")},
        }
        row["segment"] = text({"segment": item.get("segment", "all")}, "segment")
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,100}", row["indicator_id"]) or row["indicator_id"] in {
            "q_raw",
            "a_raw",
            "c_raw",
            "d_raw",
        }:
            raise ValueError("Mã chỉ tiêu thứ cấp không hợp lệ hoặc trùng chỉ số theo ô.")
        if row["unit"] not in UNITS:
            raise ValueError("Đơn vị chưa được hỗ trợ; cần kiểm tra ý nghĩa trước khi mở rộng.")
        if not row["source_page"].isdigit() or not 1 <= int(row["source_page"]) <= pages:
            raise ValueError("Trang nguồn phải tồn tại trong PDF (đánh số từ 1).")
        metadata = item.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError("metadata chỉ tiêu cần object JSON.")
        raw_value = item.get("value")
        try:
            value = None if raw_value is None else Decimal(str(raw_value))
        except InvalidOperation as error:
            raise ValueError("Giá trị cần số thập phân hoặc null.") from error
        if value is not None and (not value.is_finite() or value < 0 or (row["unit"] == "%" and value > 100)):
            raise ValueError("Giá trị ngoài miền hợp lệ.")
        if value is None and not metadata.get("missing_reason"):
            raise ValueError("Chỉ tiêu thiếu giá trị cần missing_reason, không tự điền 0.")
        row.update(
            value=value,
            study_sample_size=sample,
            denominator=positive_integer(item.get("denominator"), "denominator"),
        )
        row["metadata"] = {
            **shared_metadata,
            **metadata,
            **provenance,
            "indicator_name": row["indicator_name"],
            "reviewed_at": common["reviewed_at"],
            "observation_status": "secondary_report",
            "local_survey": False,
            "source_page_numbering": "PDF, bắt đầu từ 1",
            "page_count": pages,
        }
        key = tuple(row[field] for field in KEY)
        if key in keys:
            raise ValueError("Trùng khóa chỉ tiêu/phân nhóm trong cùng batch.")
        keys.add(key)
        # Đảm bảo mọi metadata lưu được trước khi bắt đầu ghi DB.
        json.dumps(row["metadata"], ensure_ascii=False, allow_nan=False)
        rows.append(row)
    return rows
