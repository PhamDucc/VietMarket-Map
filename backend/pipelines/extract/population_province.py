"""Dân số tỉnh: CSV số thập phân chuẩn hoặc bản xuất XLSX NSO đã kiểm tra cấu trúc."""

import csv
import re
import unicodedata
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pipelines.extract.admin_boundaries import read_catalog
from pipelines.load.admin_boundaries import GEOGRAPHY_VERSION

FIELDS = [
    "geo_code",
    "period",
    "population",
    "unit",
    "source_id",
    "source_url",
    "geography_version",
    "source_note",
]
NSO_URL = "https://www.nso.gov.vn/so-lieu-thong-ke/"
REGIONS = {
    "Đồng bằng sông Hồng",
    "Trung du và miền núi phía Bắc",
    "Bắc Trung Bộ",
    "Duyên hải Nam Trung Bộ và Tây Nguyên",
    "Đông Nam Bộ",
    "Đồng bằng sông Cửu Long",
}


def province_codes() -> set[str]:
    return {r["geo_code"] for r in read_catalog() if r["level"] == "tinh"}


def validate(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    if not rows:
        raise ValueError("Không có dòng dữ liệu dân số tỉnh.")
    result = []
    keys = set()
    errors = []
    batches = set()
    allowed = province_codes()
    for line, row in enumerate(rows, 2):
        try:
            if any(not (row.get(k) or "").strip() for k in FIELDS[:-1]):
                raise ValueError("thiếu mã/kỳ/giá trị/đơn vị/nguồn/URL/phiên bản")
            code = row["geo_code"].strip()
            if code not in allowed:
                raise ValueError("mã không thuộc danh mục 34 tỉnh (giữ số 0 đầu)")
            period = row["period"].strip()
            if not re.fullmatch(r"\d{4}", period):
                raise ValueError("kỳ phải là năm bốn chữ số")
            raw = row["population"].strip()
            if not re.fullmatch(r"\d+(?:\.\d+)?", raw):
                raise ValueError(
                    "dân số phải hữu hạn, không âm; dùng dấu chấm thập phân, không dấu nhóm nghìn"
                )
            unit = row["unit"].strip()
            if unit not in ("người", "nghìn người"):
                raise ValueError("đơn vị phải là người hoặc nghìn người")
            version = row["geography_version"].strip()
            if version != GEOGRAPHY_VERSION:
                raise ValueError("phiên bản địa giới không khớp catalog của dự án")
            source = row["source_id"].strip()
            if not re.fullmatch(r"[a-z][a-z0-9_]{1,60}", source) or source in (
                "worldpop",
                "demo",
                "pop_manual",
            ):
                raise ValueError("source_id cần riêng cho nguồn công bố cấp tỉnh")
            url = row["source_url"].strip()
            parsed = urlparse(url)
            if (
                parsed.scheme not in ("http", "https")
                or not parsed.netloc
                or parsed.username
                or parsed.password
            ):
                raise ValueError("URL nguồn không hợp lệ")
            if (code, period) in keys:
                raise ValueError("trùng cặp mã–kỳ")
            keys.add((code, period))
            batches.add((period, version, unit, source, url))
            result.append(
                {
                    **row,
                    "geo_code": code,
                    "period": period,
                    "source_id": source,
                    "source_url": url,
                    "unit": unit,
                    "geography_version": version,
                    "value": Decimal(raw) * (1000 if unit == "nghìn người" else 1),
                }
            )
        except ValueError as error:
            errors.append(f"Dòng {line}: {error}")
    if errors:
        raise ValueError("\n".join(errors))
    if len(batches) != 1:
        raise ValueError("Một batch chỉ nhận cùng kỳ, phiên bản, đơn vị và nguồn; không trộn dữ liệu.")
    return result


def read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return validate(list(csv.DictReader(stream)))


def export_template(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for code in sorted(province_codes()):
            writer.writerow(
                dict(
                    geo_code=code,
                    period="2025",
                    population="",
                    unit="nghìn người",
                    source_id="nso_province_2025",
                    source_url=NSO_URL,
                    geography_version=GEOGRAPHY_VERSION,
                    source_note="Dân số trung bình; cần xác nhận trạng thái sơ bộ/chính thức từ nguồn.",
                )
            )


def read_nso_xlsx(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Đọc đúng bản xuất một năm/một chỉ tiêu; không phải trình đọc Excel tổng quát."""
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(path) as archive:
        sheets = [p for p in archive.namelist() if p.startswith("xl/worksheets/") and p.endswith(".xml")]
        if len(sheets) != 1:
            raise ValueError("Bản xuất NSO cần duy nhất một worksheet.")
        strings = (
            [
                "".join(s.itertext())
                for s in ET.fromstring(archive.read("xl/sharedStrings.xml")).findall("s:si", ns)
            ]
            if "xl/sharedStrings.xml" in archive.namelist()
            else []
        )
        cells = {}
        for cell in ET.fromstring(archive.read(sheets[0])).findall(".//s:sheetData/s:row/s:c", ns):
            if cell.find("s:f", ns) is not None:
                raise ValueError("Không nhận công thức hoặc cached value trong bản xuất nguồn.")
            value_node = cell.find("s:v", ns)
            text = (value_node.text or "") if value_node is not None else "".join(cell.itertext())
            cells[cell.attrib["r"]] = strings[int(text)] if cell.get("t") == "s" else text or ""
    period = cells.get("B3", "")
    if not re.fullmatch(r"\d{4}", period) or cells.get("B4") != "Dân số trung bình (Nghìn người)":
        raise ValueError("Sai cấu trúc B3 năm/B4 chỉ tiêu và đơn vị của bản xuất NSO.")
    if any(re.fullmatch(r"[C-Z]+\d+", key) and value.strip() for key, value in cells.items()):
        raise ValueError("Bản xuất có thêm cột/năm/chỉ tiêu chưa được hỗ trợ.")

    def normalized(name: str) -> str:
        return re.sub(r"^(thành phố|tỉnh|tp\.)\s*", "", unicodedata.normalize("NFC", name).strip().casefold())

    lookup = {normalized(r["name"]): r["geo_code"] for r in read_catalog() if r["level"] == "tinh"}
    if len(lookup) != len(province_codes()):
        raise ValueError("Danh mục có tên tỉnh không khớp duy nhất; cần đối chiếu mã thủ công.")
    rows = []
    published = None
    skipped = []
    for key, name in cells.items():
        if not key.startswith("A") or not key[1:].isdigit() or int(key[1:]) < 5:
            continue
        value = cells.get("B" + key[1:], "")
        if name == "CẢ NƯỚC":
            if published is not None or not re.fullmatch(r"\d+(?:\.\d+)?", value):
                raise ValueError("Dòng cả nước trùng hoặc không hợp lệ.")
            published = Decimal(value) * 1000
        elif name in REGIONS:
            skipped.append(name)
        elif normalized(name) in lookup:
            rows.append(
                dict(
                    geo_code=lookup[normalized(name)],
                    period=period,
                    population=value,
                    unit="nghìn người",
                    source_id=f"nso_province_{period}",
                    source_url=NSO_URL,
                    geography_version=GEOGRAPHY_VERSION,
                    source_note=f"Dân số trung bình, ô {key}/B{key[1:]}; chưa xác nhận sơ bộ/chính thức.",
                )
            )
        else:
            raise ValueError(f"Địa phương chưa đối chiếu tại {key}: {name}")
    checked = validate(rows)
    total = sum((r["value"] for r in checked), Decimal(0))
    report = {
        "published_national_population": str(published) if published is not None else None,
        "province_sum": str(total),
        "difference_people": str(total - published) if published is not None else None,
        "excluded_regions": skipped,
        "publication_status": "chưa xác nhận sơ bộ/chính thức",
    }
    return checked, report
