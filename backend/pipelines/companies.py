"""Import public directory CSV and optionally a manually approved GeoJSON."""

import argparse
import csv
import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Any

import psycopg

from pipelines.load.common import connect


def normalize(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).split())


def records(path: Path) -> list[tuple[str, ...]]:
    seen = set()
    rows: list[tuple[str, ...]] = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"site_id", "ten", "dia_chi"} <= set(reader.fieldnames or []):
            raise ValueError("Expected site_id, ten, dia_chi")
        for i, row in enumerate(reader, 2):
            if None in row:
                raise ValueError(f"Invalid CSV line {i}")
            sid, name, address, tax, kind, sector, status, source = [
                normalize(row.get(k) or "")
                for k in ("site_id", "ten", "dia_chi", "ma_so", "loai_hinh", "nganh", "tinh_trang", "nguon")
            ]
            if not sid or not name or sid in seen:
                raise ValueError(f"Missing name or duplicate site_id at line {i}")
            if tax and not re.fullmatch(r"[0-9]{10}(?:-?[0-9]{3})?", tax):
                raise ValueError(f"Check tax identifier on line {i}")
            seen.add(sid)
            rows.append(
                (
                    sid,
                    tax.replace("-", ""),
                    name,
                    kind,
                    address,
                    address.casefold(),
                    sector,
                    status,
                    source or path.name,
                )
            )
    if not rows:
        raise ValueError("Empty directory")
    return rows


def import_sites(conn: psycopg.Connection, rows: list[tuple[str, ...]]) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO companies(tax_code,name,industry,status) VALUES(%s,%s,%s,%s)
            ON CONFLICT(tax_code) DO UPDATE SET
                name=CASE WHEN companies.status<>'' AND excluded.status='' THEN companies.name ELSE excluded.name END,
                industry=COALESCE(NULLIF(excluded.industry,''),companies.industry),
                status=COALESCE(NULLIF(excluded.status,''),companies.status)""",
            [(t, n, ind, status) for _, t, n, _, _, _, ind, status, _ in rows if len(t) == 10],
        )
        cur.executemany(
            """INSERT INTO company_locations(site_id,tax_code,registration_code,name,kind,address,address_norm,industry,status,source)
            VALUES (%s,NULLIF(%s,''),NULLIF(%s,''),%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(site_id) DO UPDATE SET registration_code=excluded.registration_code,name=excluded.name,kind=excluded.kind,
              address=excluded.address,address_norm=excluded.address_norm,industry=excluded.industry,
              status=excluded.status,source=excluded.source,tax_code=excluded.tax_code,imported_at=CURRENT_DATE
            """,
            [
                (sid, t if len(t) == 10 else "", t, n, k, a, an, ind, st, src)
                for sid, t, n, k, a, an, ind, st, src in rows
            ],
        )


def apply_points(conn: psycopg.Connection, fc: dict[str, Any]) -> int:
    seen = set()
    with conn.cursor() as cur:
        for f in fc["features"]:
            p = f["properties"]
            sid = p["site_id"]
            evidence = normalize(p.get("bang_chung", ""))
            x, y = f["geometry"]["coordinates"]
            if (
                sid in seen
                or not evidence
                or f["geometry"]["type"] != "Point"
                or not all(map(math.isfinite, (x, y)))
            ):
                raise ValueError(f"Bad review for {sid}")
            seen.add(sid)
            cur.execute(
                """WITH point AS (SELECT ST_SetSRID(ST_Point(%s,%s),4326) AS geom)
                UPDATE company_locations s SET review='verified',geom=point.geom,ward_code=a.geo_code,
                evidence=%s,attribution=%s FROM admin_units a,point
                WHERE s.site_id=%s AND s.address_norm=%s AND s.name=%s
                AND COALESCE(s.registration_code,'')=%s AND a.geo_code=%s AND a.parent_code='01' AND a.level='xa_phuong' AND ST_Contains(a.geom,point.geom)
                RETURNING s.site_id""",
                (
                    x,
                    y,
                    evidence,
                    p.get("ghi_cong") or p.get("nguon_toa_do"),
                    sid,
                    normalize(p["dia_chi"]).casefold(),
                    normalize(p["ten"]),
                    normalize(p.get("ma_so") or "").replace("-", ""),
                    p["ma_xa_gis"],
                ),
            )
            if cur.fetchone() is None:
                raise ValueError(f"Review does not match site or ward: {sid}")
    return len(seen)


def apply_outcomes(conn: psycopg.Connection, path: Path) -> set[str]:
    """Record manual negative decisions, without overwriting a verified location."""
    done: set[str] = set()
    with path.open(encoding="utf-8-sig", newline="") as f, conn.cursor() as cur:
        reader = csv.DictReader(f)
        if not {"site_id", "ten", "dia_chi", "review", "bang_chung"} <= set(reader.fieldnames or []):
            raise ValueError("Missing decision columns")
        for line, row in enumerate(reader, 2):
            sid = normalize(row["site_id"] or "")
            decision = row["review"]
            note = normalize(row["bang_chung"] or "")
            if not sid or sid in done or not note or decision not in {"unmatched", "rejected"}:
                raise ValueError(f"Invalid decision on line {line}")
            done.add(sid)
            cur.execute(
                """SELECT address,review,evidence FROM company_locations WHERE site_id=%s
                 AND name=%s AND address_norm=%s AND review<>'verified' FOR UPDATE""",
                (sid, normalize(row["ten"] or ""), normalize(row["dia_chi"] or "").casefold()),
            )
            site = cur.fetchone()
            if site is None:
                raise ValueError(f"Check pending site on line {line}")
            if site[1:] == (decision, note):
                continue
            cur.execute(
                "UPDATE company_locations SET review=%s,evidence=%s WHERE site_id=%s", (decision, note, sid)
            )
            cur.execute(
                """INSERT INTO location_reviews(site_id,address,review,evidence)
                    VALUES (%s,%s,%s,%s)""",
                (sid, site[0], decision, note),
            )
    return done


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--approved", type=Path)
    parser.add_argument("--outcomes", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    rows = records(args.directory)
    print(f"Sites: {len(rows)}, distinct addresses: {len({r[5] for r in rows if r[5]})}")
    if args.apply:
        with connect() as conn:
            import_sites(conn, rows)
            approved = json.loads(args.approved.read_text("utf-8-sig")) if args.approved else None
            if args.outcomes:
                done = apply_outcomes(conn, args.outcomes)
                if approved and any(f["properties"]["site_id"] in done for f in approved["features"]):
                    raise ValueError("Conflicting review decisions for one site")
                print("Reviewed without coordinates:", len(done))
            if approved:
                print("Approved:", apply_points(conn, approved))


if __name__ == "__main__":
    main()
