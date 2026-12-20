"""Preview mapped addresses without including them in validated business metrics."""

import argparse
import csv
import math
from pathlib import Path

import psycopg

from pipelines.companies import normalize
from pipelines.load.common import connect


def import_candidates(conn: psycopg.Connection, path: Path, provider: str, *, replace: bool = False) -> int:
    if provider not in {"osm", "wemap"}:
        raise ValueError("Choose a supported source")
    field = "osm_id" if provider == "osm" else "ung_vien"
    candidates = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"site_id", "ten", "dia_chi", field, "lon", "lat", "ma_xa_gis"} <= set(
            reader.fieldnames or []
        ):
            raise ValueError("Check the address file header")
        for i, row in enumerate(reader, 2):
            if not row[field] or not row["ma_xa_gis"]:
                continue
            if provider == "wemap" and row.get("kiem_tra_ranh") != "trong_ha_noi":
                continue
            x, y = float(row["lon"]), float(row["lat"])
            if not (math.isfinite(x) and math.isfinite(y) and 105 <= x <= 107 and 20 <= y <= 22):
                raise ValueError(f"Check point on line {i}")
            candidates.append(
                (
                    row["site_id"],
                    provider,
                    row[field],
                    row.get("phuong_phap") or ("geocoding" if provider == "wemap" else "unknown"),
                    row.get("nhan") or row.get("query") or "",
                    row.get("ghi_cong") or provider,
                    row["ma_xa_gis"],
                    x,
                    y,
                    normalize(row["ten"]),
                    normalize(row["dia_chi"]).casefold(),
                )
            )
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("""CREATE TEMP TABLE staged_points(site_id text,provider text,external_id text,method text,
            label text,attribution text,ward_code text,x float8,y float8,name text,address_norm text,
            PRIMARY KEY(site_id,provider,external_id)) ON COMMIT DROP""")
        with cur.copy("COPY staged_points FROM STDIN") as cp:
            for item in candidates:
                cp.write_row(item)
        if replace:
            if not candidates:
                raise ValueError("Refusing empty replacement")
            cur.execute(
                """DELETE FROM address_candidates c WHERE c.provider=%s
             AND EXISTS (SELECT 1 FROM staged_points s WHERE s.site_id=c.site_id)
             AND NOT EXISTS (SELECT 1 FROM staged_points s WHERE s.site_id=c.site_id AND s.external_id=c.external_id)""",
                (provider,),
            )
        cur.execute("""INSERT INTO address_candidates(site_id,provider,external_id,method,label,attribution,ward_code,geom)
            SELECT p.site_id,p.provider,p.external_id,p.method,p.label,p.attribution,p.ward_code,ST_SetSRID(ST_Point(p.x,p.y),4326)
            FROM staged_points p JOIN company_locations s ON s.site_id=p.site_id AND s.name=p.name AND s.address_norm=p.address_norm
            JOIN admin_units a ON a.geo_code=p.ward_code AND a.level='xa_phuong' AND a.parent_code='01'
                 AND ST_Contains(a.geom,ST_SetSRID(ST_Point(p.x,p.y),4326))
            ON CONFLICT(site_id,provider,external_id) DO UPDATE SET method=excluded.method,label=excluded.label,ward_code=excluded.ward_code,
            geom=excluded.geom,attribution=excluded.attribution,imported_at=CURRENT_DATE""")
        if cur.rowcount != len(candidates):
            raise ValueError("Review candidates that no longer match the directory or ward geometry")
        cur.execute("DROP TABLE pg_temp.staged_points")
    return len(candidates)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("provider", choices=["osm", "wemap"])
    ap.add_argument("file", type=Path)
    ap.add_argument(
        "--replace-sites",
        action="store_true",
        help="Replace candidates only for incoming site IDs and provider",
    )
    args = ap.parse_args()
    with connect() as db:
        print(
            "Candidate points:", import_candidates(db, args.file, args.provider, replace=args.replace_sites)
        )
