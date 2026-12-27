"""Build a replaceable local catalogue from the two Hanoi export directories."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import re
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from typing import Any

import shapely
from shapely.geometry import shape

from app.services.expansion import INDEX, LAYERS, fold
from pipelines.load.common import DATA_DIR

PACKAGES = ("hanoi_market_expansion_20261226_1019", "hanoi_market_expansion_batch2_20261226_1027")
LAYOUT = (
    "",
    "business",
    "food",
    "retail",
    "residential",
    "offices",
    "education",
    "health",
    "access",
    "rent",
    "economy",
    "address",
)
EXCLUDED = {12: "ENRICHMENT", 13: "POSSIBLE_DUPLICATE", 14: "REJECTED"}
# Nhật ký để trong bộ nhớ: SQLite không tạo được tệp -journal trên thư mục Docker gắn từ Windows.
# Tệp luôn dựng ở chỗ tạm rồi mới thay vào nên không mất an toàn.
SCHEMA = """
PRAGMA journal_mode=MEMORY;
CREATE TABLE records(
 id TEXT PRIMARY KEY, batch INTEGER, layer TEXT, category TEXT, subtype TEXT,
 name TEXT, address TEXT, ward TEXT, ward_name TEXT, lon REAL, lat REAL,
 score REAL, confidence TEXT, method TEXT, source TEXT, license TEXT, observed TEXT,
 unit TEXT, price REAL, upper_price REAL, area REAL, search TEXT, source_id TEXT,
 accuracy TEXT, verified INTEGER DEFAULT 0 CHECK(verified=0)
);
CREATE TABLE reviews(batch INTEGER, site_id TEXT, warning TEXT);
CREATE TABLE stats(payload TEXT);
"""
CONTACT = re.compile(r"(?i)[^\s@]+@[^\s@]+|(?<!\d)(?:\+?84|0)(?:[\s.()-]*\d){9,10}(?!\d)")


def text(value: Any) -> str:
    return CONTACT.sub("[ẩn]", " ".join(str(value or "").split()))[:260]


def number(value: Any) -> float | None:
    if value in ("", None):
        return None
    x = float(value)
    if not math.isfinite(x):
        raise ValueError("Non-finite number")
    return x


def check_package(folder: Path) -> list[Path]:
    manifest = json.loads((folder / "15_quality_reports/manifest.json").read_text("utf-8-sig"))
    files: set[Path] = set()
    for item in manifest["files"]:
        path = (folder / item["path"]).resolve()
        if not path.is_relative_to(folder.resolve()) or path in files:
            raise ValueError("Unsafe or duplicate path in manifest")
        with path.open("rb") as stream:
            if (
                path.stat().st_size != item["size_bytes"]
                or hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]
            ):
                raise ValueError(f"Invalid checksum: {path.name}")
        files.add(path)
    paths = sorted(folder.glob("[0-1][0-9]_*/*.jsonl.gz"))
    matches = folder / "15_quality_reports/company_address_matches.csv"
    if (
        not paths
        or len(files) != manifest["file_count"]
        or any(f.resolve() not in files for f in [*paths, matches])
        or {f.resolve() for f in paths} != {p for p in files if p.name.endswith(".jsonl.gz")}
    ):
        raise ValueError("Incomplete manifest")
    return paths


def record(row: dict[str, Any], batch: int, group: int) -> tuple[Any, ...]:
    layer = LAYOUT[group]
    if group == 9:
        kind = row["listing_type"]
        if kind.endswith("_SALE_ASKING"):
            layer = "sale"
        elif not kind.endswith("_RENT_ASKING"):
            raise ValueError("Unknown listing type")
    unit = row["price_unit"]
    if (
        layer == "sale"
        and unit != "VND_total_sale"
        or layer == "rent"
        and unit not in ("", "USD/m2/month", "VND/month")
    ):
        raise ValueError("Unexpected currency or period")
    usd = unit == "USD/m2/month"
    price = number(row["rent_usd_m2_min"] if usd else row["price_vnd"])
    upper = number(row["rent_usd_m2_max"]) if usd else None
    area = number(row["area_m2"])
    if any(x is not None and x <= 0 for x in (price, upper, area)):
        raise ValueError("Non-positive price or area")
    if bool(unit) != (price is not None) or (upper is not None and (price is None or upper < price)):
        raise ValueError("Invalid price range or missing unit")
    score = number(row["confidence_score"])
    if score is not None and not 0 <= score <= 1:
        raise ValueError("Invalid confidence")
    lon, lat = number(row["longitude"]), number(row["latitude"])
    ward = row["ward_code"]
    if layer in ("rent", "sale") and (lon is None or lat is None):
        # A partial source coordinate cannot be used to place a listing.
        lon = lat = None
    if (lon is None) != (lat is None) or (lon is None and layer not in ("sale", "rent", "economy")):
        raise ValueError("Missing coordinates")
    if layer == "economy" and (lon is not None or ward != "01"):
        raise ValueError("Expected a city-level reference")
    if layer in ("rent", "sale") and lon is None and ward:
        raise ValueError("Unlocated listing has a ward")
    name, address = text(row["name"]), text(row["address_raw"] or row["address_normalized"])
    ident = row["record_id"]
    if not ident or not row["source_id"] or not row["source_license"]:
        raise ValueError("Missing provenance")
    search = fold(
        " ".join(
            [
                ident,
                name,
                address,
                text(row["brand"]),
                row["subcategory"].replace("_", " "),
                row["ward_name"] if ward else "",
                row["category"],
            ]
        )
    )
    return (
        ident,
        batch,
        layer,
        row["category"],
        row["subcategory"],
        name,
        address,
        ward,
        row["ward_name"] if ward else "",
        lon,
        lat,
        score,
        row["confidence_level"],
        row["coordinate_method"],
        row["source_name"],
        row["source_license"],
        row["source_updated_at"] or row["collected_at"][:10],
        unit,
        price,
        upper,
        area,
        search,
        row["source_id"],
        row["coordinate_accuracy"],
        0,
    )


def validate_geography(db: sqlite3.Connection, boundaries: Path) -> None:
    areas = json.loads(boundaries.read_text("utf-8-sig"))["features"]
    codes = [f["properties"]["ma_xa"] for f in areas]
    if len(set(codes)) != 126 or len(codes) != 126:
        raise ValueError("Expected 126 wards")
    polygons = [shape(f["geometry"]) for f in areas]
    tree = shapely.STRtree(polygons)
    cursor = db.execute("SELECT id,ward,lon,lat FROM records WHERE lon IS NOT NULL")
    while rows := cursor.fetchmany(4096):
        idx, areas_idx = tree.query(shapely.points([(r[2], r[3]) for r in rows]), predicate="within")
        if (
            len(idx) != len(rows)
            or len(set(idx)) != len(rows)
            or any(rows[k][1] != codes[j] for k, j in zip(idx, areas_idx, strict=True))
        ):
            raise ValueError(f"Invalid ward assignment in chunk starting at {rows[0][0]}")


def ingest(db: sqlite3.Connection, folder: Path, batch: int) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for file in check_package(folder):
        group = int(file.parent.name[:2])
        if not 1 <= group <= 14:
            raise ValueError("Unknown group")
        data = []
        with gzip.open(file, "rt", encoding="utf8") as lines:
            for line in lines:
                row = json.loads(line)
                status = row["duplicate_status"]
                counts[status] += 1
                if row["verified"] is not False:
                    raise ValueError("Unexpected verification")
                if group in EXCLUDED:
                    if EXCLUDED[group] != status:
                        raise ValueError("Wrong review bucket")
                    continue
                if status == "NEW_LAYER":
                    continue
                if status != "NEW_UNIQUE":
                    raise ValueError("Unexpected status")
                if group == 9 and (row["longitude"] in ("", None)) != (row["latitude"] in ("", None)):
                    counts["partial_coordinate"] += 1
                data.append(record(row, batch, group))
        if data:
            db.executemany("INSERT INTO records VALUES (" + ",".join("?" * len(data[0])) + ")", data)
    with (folder / "15_quality_reports/company_address_matches.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        for match in csv.DictReader(f):
            if match["verified"] != "False" or match["requires_manual_review"] != "True":
                raise ValueError("Unsafe match")
            db.execute(
                "INSERT INTO reviews VALUES(?,?,?)",
                (batch, match["existing_site_id"], text(match["warning"])),
            )
            counts["manual_review"] += 1
    return dict(counts)


def build(root: Path = DATA_DIR, destination: Path = INDEX, *, apply: bool = False) -> dict[str, Any]:
    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        path = Path(tmp) / "catalog.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.executescript(SCHEMA)
            batches = [ingest(db, root / "exports" / name, i) for i, name in enumerate(PACKAGES, 1)]
            validate_geography(db, root / "raw/hn_126_danso_2025.geojson")
            db.executescript("""
                CREATE INDEX by_layer ON records(layer,ward);
                CREATE INDEX by_ward ON records(ward);
                CREATE INDEX by_coord ON records(layer,lon,lat);
            """)
            layers = [
                dict(key=k, label=LAYERS[k], total=n, points=p)
                for k, n, p in db.execute(
                    "SELECT layer,count(*),count(lon) FROM records GROUP BY layer ORDER BY layer"
                )
            ]
            total = sum(r["total"] for r in layers)
            points = sum(r["points"] for r in layers)
            wards = db.execute(
                "SELECT DISTINCT ward,ward_name FROM records WHERE lon IS NOT NULL ORDER BY ward_name"
            ).fetchall()
            if len(wards) != 126 or [b["NEW_UNIQUE"] for b in batches] != [80416, 35032]:
                raise ValueError("Unexpected coverage or batch size")
            summary = dict(
                batches=batches,
                total=total,
                points=points,
                layers=layers,
                wards=wards,
                sources=db.execute("SELECT DISTINCT source,license FROM records ORDER BY source").fetchall(),
            )
            db.execute("INSERT INTO stats VALUES (?)", (json.dumps(summary, ensure_ascii=False),))
            db.commit()
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError("Invalid index")
        if apply:
            os.replace(path, destination)
        return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--apply", action="store_true", help="Publish after validation; default is a dry run")
    result = build(apply=cli.parse_args().apply)
    print({key: result[key] for key in ("total", "points", "batches", "layers")})
