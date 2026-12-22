"""Load offline map evidence atomically. Never assign or edit a reviewed location."""

import argparse
import gzip
import json
import math
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import psycopg
import shapely as sh

from pipelines.companies import normalize
from pipelines.load.common import connect

POINTS = {"house_number", "nearby_duplicates", "building", "company_name", "local_number", "local_building"}
ALLEY_EXTENSION_METHODS = {"alley_number", "alley_interpolation", "alley_mouth_estimate"}
EXTENSION_METHODS = {"building_alias", "address_range", "extended_interpolation"} | ALLEY_EXTENSION_METHODS
METHODS = {
    "A": POINTS,
    "B": POINTS,
    "C": POINTS,
    "I": {"interpolation"},
    "N": {"number_reference"},
    "Z": {"locality"},
    "R": {"alley", "street"},
}


def checked(item: dict[str, Any], *, extension: bool = False) -> tuple[Any, ...]:
    tier = item["tier"]
    allowed_methods = {"E": EXTENSION_METHODS} if extension else METHODS
    ids = item["osm_ids"]
    geom = sh.from_wkt(item["wkt"])
    ward_code = item["ward_code"]
    if (
        item["method"] not in allowed_methods.get(tier, set())
        or not isinstance(ids, list)
        or not ids
        or not all(isinstance(i, str) for i in ids)
        or len(set(ids)) != len(ids)
        or any(
            v is not None and (type(v) is not int or v < 1)
            for v in (item.get("street_id"), item.get("historic_id"))
        )
        or not all(re.fullmatch(r"(?:way|node)/[1-9]\d*", i) for i in ids)
        or not all(isinstance(item[k], str) and item[k].strip() for k in ("reason", "attribution", "label"))
        or (
            tier != "R"
            and (not isinstance(ward_code, str) or not ward_code.strip() or geom.geom_type != "Point")
        )
        or (tier == "R" and geom.geom_type not in {"LineString", "MultiLineString"})
        or geom.is_empty
        or not geom.is_valid
        or sh.get_coordinate_dimension(geom) != 2
        or not sh.box(105, 20, 107, 22).covers(geom)
    ):
        raise ValueError("Invalid offline map evidence")
    distance = item.get("distance_m")
    span = item.get("span_m")
    if not all(
        v is None or (not isinstance(v, bool) and isinstance(v, int | float) and math.isfinite(v) and v >= 0)
        for v in (distance, span)
    ):
        raise ValueError("Invalid distance")
    if tier == "A" and (
        distance is None
        or distance > 60
        or not item.get("historic_id")
        or not item.get("street_id")
        or item["reason"] != "khop_so_duong_gan_tuyen_hai_ranh"
    ):
        raise ValueError("Incomplete high confidence match")
    if tier == "B" and (
        (distance is not None and distance > 150)
        or not set(item["reason"].split("|"))
        <= {"thieu_ranh", "thieu_khop_so_nha_duong", "thieu_tuyen", "xa_tuyen"}
    ):
        raise ValueError("Conflicting reference evidence")
    max_span = 120 if item["reason"] == "noi_suy_co_moc_ngo" else 180
    if tier == "I" and (
        item["reason"] not in {"noi_suy_cung_chan_le", "noi_suy_co_moc_ngo"}
        or len(ids) < 2
        or span is None
        or not 3 <= span <= max_span
        or distance is None
        or distance > 60
    ):
        raise ValueError("Missing interpolation evidence")
    if tier == "E":
        if distance is None or distance > 60 or item.get("street_id") is None:
            raise ValueError("Invalid extension evidence")
        if item["method"] in {"building_alias", "address_range"} and (len(ids) != 1 or span is not None):
            raise ValueError("Invalid single-source extension evidence")
        if item["method"] == "extended_interpolation" and (
            len(ids) != 2 or span is None or not 3 <= span <= 260
        ):
            raise ValueError("Invalid extended interpolation evidence")
        if item["method"] in ALLEY_EXTENSION_METHODS:
            if distance > 25 or item.get("historic_id") is None:
                raise ValueError("Invalid alley extension evidence")
            if item["method"] == "alley_number" and (len(ids) != 1 or span is not None):
                raise ValueError("Invalid alley number evidence")
            if item["method"] == "alley_interpolation" and (
                len(ids) != 2 or span is None or not 3 <= span <= 150
            ):
                raise ValueError("Invalid alley interpolation evidence")
            if item["method"] == "alley_mouth_estimate" and (
                len(ids) != 2
                or not any(i.startswith("way/") for i in ids)
                or span is None
                or not 3 <= span <= 100
            ):
                raise ValueError("Invalid alley mouth estimate evidence")
    return (
        tier,
        item["method"],
        item["label"],
        item["reason"],
        item["attribution"],
        ids,
        ward_code,
        "SRID=4326;" + geom.wkt,
        distance,
        span,
        item.get("historic_id"),
        item.get("street_id"),
    )


def records(path: Path, *, extension: bool = False) -> Iterator[tuple[Any, ...]]:
    with gzip.open(path, "rt", encoding="utf-8") as src:
        for line, text in enumerate(src, 1):
            try:
                row = json.loads(text)
                sid, name, address, registration = (
                    normalize(row[k]) for k in ("site_id", "ten", "dia_chi", "ma_so")
                )
                if not sid or not name or (row["location"] is not None and not address):
                    raise ValueError("Invalid identity")
                if extension and row["location"] is None:
                    raise ValueError("Extension batch requires tier E points")
                detail = (
                    checked(row["location"], extension=extension)
                    if row["location"] is not None
                    else (None,) * 12
                )
                yield sid, name, address.casefold(), registration.replace("-", ""), *detail
            except (AttributeError, TypeError, ValueError, KeyError, sh.errors.GEOSException) as exc:
                raise ValueError(f"Invalid company map line {line}") from exc


def load(conn: psycopg.Connection, path: Path, *, extension: bool = False) -> dict[str, int]:
    """Null observations clear only their own previous evidence, e.g. after a fresh OSM extract.

    When extension=True, atomically replace company_map_extension with tier E points only.
    """
    counts: Counter[str] = Counter()
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("""CREATE TEMP TABLE staged_company_map(
             site_id text PRIMARY KEY,name text,address_norm text,registration text,tier text,method text,
             label text,reason text,attribution text,osm_ids text[],ward_code text,geom geometry(Geometry,4326),
             distance_m float8,span_m float8,historic_id bigint,street_id bigint) ON COMMIT DROP""")
        with cur.copy("COPY staged_company_map FROM STDIN") as cp:
            for r in records(path, extension=extension):
                cp.write_row(r)
                counts[r[4] or "unmapped"] += 1
        if not counts or counts.total() == counts["unmapped"]:
            raise ValueError("Empty map batch")
        if extension:
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('company_map_extension'), 9)")
        # Lock even records with no evidence until replacement completes.
        cur.execute("""SELECT s.site_id FROM company_locations s JOIN staged_company_map p USING(site_id)
             WHERE s.name=p.name AND s.address_norm=p.address_norm AND coalesce(s.registration_code,'')=p.registration
             ORDER BY s.site_id FOR UPDATE OF s""")
        if cur.rowcount != counts.total():
            raise ValueError("Stale map snapshot or missing directory record")
        # Clipped road WKT is rounded at export. Allow roughly 11 cm for those lines only.
        cur.execute("""WITH boundaries AS MATERIALIZED (
                 SELECT geo_code,level,geom,ST_Buffer(geom,0.000001) AS padded
                 FROM admin_units WHERE (level='xa_phuong' AND parent_code='01') OR (level='tinh' AND geo_code='01'))
              SELECT p.site_id FROM staged_company_map p
              LEFT JOIN boundaries a ON a.geo_code=p.ward_code AND a.level='xa_phuong'
              LEFT JOIN boundaries city ON city.geo_code='01' AND city.level='tinh'
              WHERE p.tier IS NOT NULL AND CASE
                WHEN p.tier<>'R' THEN a.geom IS NULL OR NOT ST_Contains(a.geom,p.geom)
                WHEN p.ward_code IS NOT NULL THEN a.geom IS NULL OR NOT ST_CoveredBy(p.geom,a.padded)
                ELSE city.geom IS NULL OR NOT ST_CoveredBy(p.geom,city.padded)
              END LIMIT 1""")
        if bad := cur.fetchone():
            raise ValueError(f"Map geometry outside the declared area for {bad[0]}")
        if extension:
            cur.execute("DELETE FROM company_map_extension")
            cur.execute("""INSERT INTO company_map_extension(site_id,tier,method,label,reason,attribution,
                        osm_ids,ward_code,geom,distance_m,span_m,historic_id,street_id)
                    SELECT site_id,tier,method,label,reason,attribution,osm_ids,ward_code,geom,
                        distance_m,span_m,historic_id,street_id
                    FROM staged_company_map""")
        else:
            cur.execute(
                """DELETE FROM company_map_evidence e USING staged_company_map p WHERE e.site_id=p.site_id"""
            )
            cur.execute("""INSERT INTO company_map_evidence(site_id,tier,method,label,reason,attribution,
                        osm_ids,ward_code,geom,distance_m,span_m,historic_id,street_id)
                    SELECT site_id,tier,method,label,reason,attribution,osm_ids,ward_code,geom,
                        distance_m,span_m,historic_id,street_id
                    FROM staged_company_map WHERE tier IS NOT NULL""")
        cur.execute("DROP TABLE pg_temp.staged_company_map")
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--extension", action="store_true")
    args = parser.parse_args()
    if args.apply:
        with connect() as db:
            print(load(db, args.file, extension=args.extension))
    else:
        print(dict(Counter(r[4] or "unmapped" for r in records(args.file, extension=args.extension))))
