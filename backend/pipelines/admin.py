"""Load a single reference edition of Vietnam and Hanoi, atomically."""

import argparse
import json
from pathlib import Path

import psycopg

from pipelines.load.common import RAW_DIR, clear_source, connect, refresh

PROVINCES = set(
    [
        "01",
        "04",
        "08",
        "11",
        "12",
        "14",
        "15",
        "19",
        "20",
        "22",
        "24",
        "25",
        "31",
        "33",
        "37",
        "38",
        "40",
        "42",
        "44",
        "46",
        "48",
        "51",
        "52",
        "56",
        "66",
        "68",
        "75",
        "79",
        "80",
        "82",
        "86",
        "91",
        "92",
        "96",
    ]
)


def records(path: Path, ward: bool) -> list[tuple[str, str, str, str, str, int]]:
    raw = json.loads(path.read_text("utf-8-sig"))
    if raw.get("type") != "FeatureCollection":
        raise ValueError("Expected GeoJSON FeatureCollection")
    out = []
    seen = set()
    for feature in raw["features"]:
        p = feature["properties"]
        code = p["ma_xa" if ward else "ma_tinh"]
        name = p["ten"].strip()
        pop = p["dan_so_2025"] if ward else 0
        if (
            not isinstance(code, str)
            or not code.isascii()
            or not code.isdecimal()
            or len(code) != (5 if ward else 2)
            or code in seen
            or not name
        ):
            raise ValueError(f"Invalid or duplicate code {code}")
        if ward and (p["ma_tinh"] != "01" or not isinstance(pop, int) or pop <= 0):
            raise ValueError("Invalid Hanoi population or parent")
        g = feature["geometry"]
        if g["type"] not in ("Polygon", "MultiPolygon") or not g.get("coordinates"):
            raise ValueError("Expected a boundary")
        seen.add(code)
        out.append(
            (
                code,
                name,
                "xa_phuong" if ward else "tinh",
                "01" if ward else "VN",
                json.dumps(g, allow_nan=False),
                pop,
            )
        )
    if ward:
        if (
            len(seen) != 126
            or sum(r[1].startswith("Phường ") for r in out) != 51
            or sum(r[1].startswith("Xã ") for r in out) != 75
            or sum(r[5] for r in out) != 8807523
        ):
            raise ValueError("Hanoi 2025 reference totals do not match")
    elif seen != PROVINCES:
        raise ValueError("Expected the 34 province codes")
    return out


def load(conn: psycopg.Connection, rows: list[tuple[str, str, str, str, str, int]]) -> None:
    with conn.cursor() as cur:
        cur.execute("""CREATE TEMP TABLE batch_admin (
          code text PRIMARY KEY, name text, level text, parent text,
          geom geometry(MultiPolygon,4326) NOT NULL, pop int) ON COMMIT DROP""")
        cur.executemany(
            """INSERT INTO batch_admin VALUES (%s,%s,%s,%s,
          ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)),3)),%s)""",
            rows,
        )
        cur.execute("""SELECT code FROM batch_admin
            WHERE ST_IsEmpty(geom) OR NOT ST_IsValid(geom) OR NOT ST_CoveredBy(geom,ST_MakeEnvelope(100,5,120,25,4326))
            OR (level='xa_phuong' AND NOT ST_Covers((SELECT geom FROM batch_admin WHERE code='01'),ST_PointOnSurface(geom)))""")
        if bad := cur.fetchall():
            raise ValueError(f"Invalid boundaries: {bad}")
        cur.execute("""SELECT geo_code FROM admin_units WHERE level='xa_phuong'
            AND geo_code NOT IN (SELECT code FROM batch_admin) AND source_id IS DISTINCT FROM 'demo' LIMIT 1""")
        if cur.fetchone():
            raise ValueError(
                "Use a separate database for the official edition. Existing boundaries were not removed."
            )
        clear_source(conn, "demo")
        cur.execute("""INSERT INTO sources(source_id,name,url,license,geo_level,updated_at) VALUES
        ('vn_geo','Vietnamese Provinces Database v5.2.0','https://github.com/thanglequoc/vietnamese-provinces-database/releases/tag/v5.2.0','MIT','Tỉnh và xã',CURRENT_DATE),
        ('hn_plan','Đề án sắp xếp Hà Nội năm 2025','https://cdn.thuvienphapluat.vn/uploads/DanLuat-BanAn/2025/3/danh-muc-dvhc-du-kien.pdf','Tham chiếu theo đề án','Xã/phường',CURRENT_DATE)
        ON CONFLICT(source_id) DO UPDATE SET updated_at=CURRENT_DATE""")
        cur.execute("""INSERT INTO admin_units(geo_code,name,level,parent_code,valid_from,geography_version,source_id,geom)
          SELECT code,name,level,parent,DATE '2025-07-01','VN-2025','vn_geo',geom FROM batch_admin
          UNION ALL SELECT 'VN','Việt Nam','quoc_gia',NULL,DATE '2025-07-01','VN-2025','vn_geo',
          ST_Multi(ST_Union(geom)) FROM batch_admin WHERE level='tinh'
          ON CONFLICT(geo_code) DO UPDATE SET name=excluded.name,geom=excluded.geom,source_id=excluded.source_id,
          parent_code=excluded.parent_code,level=excluded.level,valid_from=excluded.valid_from,geography_version=excluded.geography_version""")
        cur.execute("""INSERT INTO indicator_values(indicator_id,geo_code,geography_version,period,value,unit,source_id,observation_status,quality_flag)
        SELECT 'population',code,'VN-2025','2025',pop,'người','hn_plan','reference','Đề án 2025' FROM batch_admin WHERE level='xa_phuong'
        ON CONFLICT(indicator_id,geo_code,period,source_id) DO UPDATE SET value=excluded.value,geography_version=excluded.geography_version""")
    refresh(conn)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=RAW_DIR)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    groups = records(args.dir / "vn_34.geojson", False) + records(
        args.dir / "hn_126_danso_2025.geojson", True
    )
    print(f"{len(groups)} units, population {sum(r[-1] for r in groups)}")
    if args.apply:
        with connect() as conn:
            load(conn, groups)


if __name__ == "__main__":
    main()
