"""Normalize the public April 2026 Hanoi park annex separately from the city portal."""

import argparse
import csv
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from lay_danh_sach import safe

SOURCE = "https://hhtip.hanoi.gov.vn/vi/du-lieu-mo/thong-tin-du-lieu-danh-sach-doanh-nghiep-hoat-dong-tai-cac-khu-cong-nghiep-thanh-pho-ha-noi-6.html"
TAX = re.compile(r"[0-9]{10}(?:-?[0-9]{3})?")


def text(s):
    return " ".join(unicodedata.normalize("NFC", s or "").split())


def sheet(path):
    with ZipFile(path) as book:
        if sum(i.file_size for i in book.infolist()) > 100_000_000:
            raise ValueError("Unexpected workbook size")
        strings = ["".join(si.itertext()) for si in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
        for row in sheet.findall(".//{*}row"):
            values = {}
            for c in row.findall("{*}c"):
                column = re.sub("[0-9]", "", c.attrib["r"])
                v = c.findtext("{*}v")
                if v and column in "ABCDEF" and len(column) == 1:
                    values[column] = text(strings[int(v)] if c.get("t") == "s" else v)
            yield values


def normalize_rows(rows):
    seen = set()
    park = ""
    for row in rows:
        serial, number, name, address, registration, industry = [text(row.get(col)) for col in "ABCDEF"]
        if not serial.isdigit() or not number.isdigit():
            if name.upper().startswith(("KCN", "KHU CÔNG NGHIỆP")):
                park = name
            continue
        if not name or not park or serial in seen:
            raise ValueError("Check annex layout or duplicate serial")
        seen.add(serial)
        flags = []
        code = registration.lstrip("';").strip()
        if code and not TAX.fullmatch(code):
            flags.append("kiem_tra_ma_so")
            code = ""
        if TAX.fullmatch(address) or address.casefold().startswith(("công ty ", "cty ")):
            address = ""
            flags.append("kiem_tra_cot")
        if not address:
            flags.append("thieu_dia_chi")
        if not code:
            flags.append("thieu_ma_hop_le")
        if "kiem_tra_cot" in flags:
            industry = ""
        yield dict(
            site_id="HHTIP-20260403-" + serial,
            ten=name,
            loai_hinh="Cơ sở trong khu công nghiệp hoặc công nghệ cao",
            dia_chi=address,
            ma_so=code,
            tinh_trang="",
            nganh=industry,
            nguon=SOURCE,
            khu=park,
            ngay_cong_bo="2026-04-03",
            ghi_chu="|".join(flags),
            bo_qua="1" if not address else "",
        )


def export(path, destination):
    records = list(normalize_rows(sheet(path)))
    if len(records) != 1022 or len({r["khu"] for r in records}) != 10:
        raise ValueError("Expected 1,022 annex rows across ten sections")
    if path.resolve() == destination.resolve():
        raise ValueError("Use a separate output path")
    tmp = destination.with_name(destination.name + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        for record in records:
            writer.writerow({k: safe(v) for k, v in record.items()})
    tmp.replace(destination)
    print(
        "Annex sites",
        len(records),
        "with address",
        sum(bool(r["dia_chi"]) for r in records),
        "unique 10-digit codes",
        len({r["ma_so"] for r in records if len(r["ma_so"]) == 10}),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annex", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.annex, args.destination)
