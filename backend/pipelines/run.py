"""Chạy pipeline nạp dữ liệu: python -m pipelines.run <nguồn> [tùy chọn]

Nguồn:
  osm                  ranh giới xã/phường + điểm quan tâm từ OpenStreetMap (--probe để xem cấp hành chính)
  worldpop             dân số ước tính từ lưới WorldPop 100 m (nhãn "ước tính")
  population-template  xuất data/population_template.csv để điền dân số công bố
  population           nạp dân số công bố từ CSV đã điền (ưu tiên hơn WorldPop)
  seed-demo            dữ liệu DEMO ngẫu nhiên để thử giao diện (không dùng cho báo cáo)

Pipeline chạy độc lập với ứng dụng: nạp lại dữ liệu không cần khởi động lại app.
"""

import argparse
import collections
import datetime
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

from shapely import wkb

from pipelines.extract import admin_boundaries as admin_extract
from pipelines.extract import market_reports as market_extract
from pipelines.extract import osm as osm_extract
from pipelines.extract import population as population_extract
from pipelines.extract import population_province as province_extract
from pipelines.extract import worldpop as worldpop_extract
from pipelines.load import admin_boundaries as admin_load
from pipelines.load import brands as brand_load
from pipelines.load import common, grid_indicators, seed_demo
from pipelines.load import grid as grid_load
from pipelines.load import market_insights as market_load
from pipelines.load import osm as osm_load
from pipelines.load import population as population_load
from pipelines.load import population_province as province_load
from pipelines.load.roads import load_roads
from pipelines.load.scope import record_coverage, ward_scope
from pipelines.transform import admin_boundaries as admin_transform
from pipelines.transform import brands as brand_transform
from pipelines.transform import market_insights as market_transform
from pipelines.transform import osm as osm_transform

DEFAULT_BBOX = "20.93,105.72,21.06,105.88"


def run_brands(a: argparse.Namespace) -> None:
    path = Path(a.input)
    provenance = {"raw_file": path.name, "raw_sha256": _sha256(path)}
    records = brand_transform.parse(_read_osm(path), provenance)
    with common.connect() as conn, conn.transaction(force_rollback=not a.apply):
        scope = ward_scope(conn, a.ward_code)
        counts = brand_load.load(conn, records, scope["fetch_geom"])
        report = brand_load.export(conn, a.ward_code, scope["fetch_geom"])
        report.update(provenance=provenance, counts=counts, applied=a.apply)
    _write_report(a.out, report)
    print(f"{'Đã nạp' if a.apply else 'Xem trước, rollback'} thương hiệu: {counts}; log: {a.out}")


def run_market_reports(a: argparse.Namespace) -> None:
    data, provenance = market_extract.read(Path(a.catalog), Path(a.raw_dir))
    rows = market_transform.normalize(data, provenance)
    with common.connect() as conn, conn.transaction(force_rollback=not a.apply):
        report = market_load.load(conn, rows)
        report["applied"] = a.apply
    _write_report(a.out, report)
    print(f"{'Đã nạp' if a.apply else 'Xem trước, rollback'} {len(rows)} chỉ tiêu thứ cấp; log: {a.out}")


def run_grid_indicators(a: argparse.Namespace) -> None:
    if a.apply and (a.exclude_poi_id or a.exclude_brand):
        raise ValueError("Loại đối thủ chỉ dùng xem trước, không kết hợp --apply.")
    with common.connect() as conn, conn.transaction(force_rollback=not a.apply):
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        conn.execute("SELECT pg_advisory_xact_lock(20251215,7)")
        report = grid_indicators.compute(
            conn,
            a.ward_code,
            a.grid_version,
            a.period,
            excluded_ids=tuple(a.exclude_poi_id),
            excluded_brands=tuple(a.exclude_brand),
        )
        if a.apply:
            grid_indicators.save(conn, report)
        report["applied"] = a.apply
    _write_report(a.out, report)
    print(f"{'Đã nạp' if a.apply else 'Xem trước, rollback'} {len(report['cells'])} ô; log: {a.out}")


def run_province_template(a: argparse.Namespace) -> None:
    province_extract.export_template(Path(a.out))
    print(f"Đã xuất CSV mẫu 34 mã tỉnh: {a.out}")


def run_province(a: argparse.Namespace) -> None:
    path = Path(a.input)
    rows, reconciliation = (
        province_extract.read_nso_xlsx(path)
        if path.suffix.lower() == ".xlsx"
        else (province_extract.read_csv(path), {})
    )
    provenance = {"file": path.name, "sha256": _sha256(path), "reconciliation": reconciliation}
    with common.connect() as conn, conn.transaction(force_rollback=not a.apply):
        report = province_load.load(conn, rows, provenance)
        report["applied"] = a.apply
    _write_report(a.out, report)
    print(
        f"{'Đã nạp' if a.apply else 'Xem trước, rollback'} {len(rows)} tỉnh; VN={report['national_population']}; log: {a.out}"
    )


def run_grid(a: argparse.Namespace) -> None:
    with common.connect() as conn, conn.transaction(force_rollback=not a.apply):
        report = grid_load.build_grid(conn, a.ward_code, a.grid_version)
        report["applied"] = a.apply
        if not a.skip_population:
            tif = Path(a.tif)
            named_year = re.search(r"vnm_pop_(\d{4})_", tif.name)
            if not re.fullmatch(r"\d{4}", a.period) or (named_year and named_year[1] != a.period):
                raise ValueError("Kỳ WorldPop phải là năm bốn chữ số và khớp năm trong tên raster nguồn.")
            geom_row = conn.execute(
                "SELECT ST_AsBinary(geom) FROM admin_units WHERE geo_code=%s", (a.ward_code,)
            ).fetchone()
            assert geom_row is not None
            groups = worldpop_extract.grid_populations(tif, wkb.loads(bytes(geom_row[0])))
            common.ensure_sources(conn, ["worldpop"])
            provenance = {
                "raster_file": tif.name,
                "raster_sha256": _sha256(tif),
                "period": a.period,
                "grid_source_id": report["source_id"],
                "method_version": "worldpop-center-utm48-v1",
            }
            report["population"] = grid_load.save_population(
                conn, a.ward_code, a.grid_version, a.period, groups, provenance
            )
        geojson = grid_load.export_geojson(conn, a.ward_code, a.grid_version)
    _write_report(a.out, report)
    _write_report(a.geojson, geojson)
    print(f"{'Đã nạp' if a.apply else 'Xem trước, rollback'}: {report['cells']} ô; log: {a.out}")


def run_admin(a: argparse.Namespace) -> None:
    raw = Path(a.raw_dir)
    provenance = json.loads(
        (admin_extract.CATALOG.parent / "admin_provenance.json").read_text(encoding="utf-8")
    )
    manifest = {
        "accessed_at": provenance["accessed_at"],
        "catalog_date": provenance["catalog_date"],
        "geography_version": admin_load.GEOGRAPHY_VERSION,
        "files": [],
    }
    for item in provenance["official_files"]:
        info = admin_extract.file_manifest(
            raw / item["file"], kind="official_catalog", accessed_at=provenance["accessed_at"]
        )
        if info["sha256"] != item["sha256"]:
            raise ValueError("XLS đã thay đổi; cần đối chiếu lại catalog trước khi nạp.")
        manifest["files"].append(info)
    province_file = raw / "ranh_gioi_tinh_osm.geojson"
    ward_file = raw / "ranh_gioi_cau_giay_osm.geojson"
    for path in (province_file, ward_file):
        manifest["files"].append(
            admin_extract.file_manifest(path, kind="osm_geometry", accessed_at=provenance["accessed_at"])
        )
    rows, audit = admin_transform.transform(
        admin_extract.read_catalog(),
        admin_extract.read_geojson(province_file),
        admin_extract.read_geojson(ward_file),
        repair_invalid=a.repair_invalid,
    )
    with common.connect() as conn:
        report = admin_load.load(conn, rows, manifest, apply=a.apply)
    report.update(manifest=manifest, mapping=audit)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'Đã nạp' if a.apply else 'Xem trước, đã rollback'}: {len(rows)} địa bàn. Log: {out}")


def parse_bbox(s: str) -> osm_extract.Bbox:
    south, west, north, east = (float(x) for x in s.split(","))
    return (south, west, north, east)


def run_osm(a: argparse.Namespace) -> None:
    with common.connect() as conn:
        scope = ward_scope(conn, a.ward_code, parse_bbox(a.bbox) if a.bbox else None)
        bbox = scope["download_bbox_south_west_north_east"]
        if a.scope_only:
            _write_report(a.out, scope)
            print(json.dumps({k: v for k, v in scope.items() if not k.endswith("geom")}, ensure_ascii=False))
            return
        if a.probe:
            data = _read_osm(Path(a.input)) if a.input else osm_extract.probe_admin_levels(bbox)
            by: dict[str, list[str]] = collections.defaultdict(list)
            for el in data["elements"]:
                tags = el.get("tags", {})
                if el.get("type") == "relation":
                    by[tags.get("admin_level", "?")].append(tags.get("name", "?"))
            for level in sorted(by):
                print(f"admin_level={level}: {len(by[level])} địa bàn, ví dụ: {', '.join(by[level][:4])}")
            return
        if a.admin_level != "6":
            raise ValueError("Phường thí điểm OSM cấp 6 đã được T03 đối chiếu; đặt ADMIN_LEVEL=6.")
        if a.skip_pois and a.skip_roads:
            raise ValueError("Chưa chọn lớp dữ liệu nào để nạp.")
        batch = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
        report: dict[str, Any] = {"batch_id": batch, "scope": scope, "layers": {}}
        conn.execute("SELECT pg_advisory_xact_lock(20251215,2)")
        # Ranh giới luôn giữ theo catalog T03; không tải danh sách phường bằng bbox.
        for layer, skip, input_path, fetch in (
            ("pois", a.skip_pois, a.input, osm_extract.fetch_pois),
            ("roads", a.skip_roads, a.roads_input, osm_extract.fetch_roads),
        ):
            if skip:
                continue
            data = _read_osm(Path(input_path)) if input_path else fetch(bbox)
            if data.get("remark"):
                raise ValueError("Overpass có remark; không nạp kết quả chưa hoàn tất.")
            raw = common.RAW_DIR / "osm" / f"{batch}-{layer}.json"
            _write_report(raw, data)
            source = f"osm_{layer}"
            common.ensure_sources(conn, [source])
            if layer == "pois":
                dates = {
                    f"{e['type']}/{e['id']}": e["timestamp"][:10]
                    for e in data["elements"]
                    if e.get("timestamp")
                }
                counts = osm_load.load_pois(
                    conn,
                    osm_transform.parse_pois(data),
                    coverage_geom=scope["coverage_geom"],
                    observed_dates=dates,
                    brand_records=brand_transform.parse(
                        data, {"raw_file": raw.name, "raw_sha256": _sha256(raw)}
                    ),
                )
            else:
                counts = {"upserted": load_roads(conn, data, scope["coverage_geom"])}
            metadata = {
                "raw_file": raw.name,
                "sha256": _sha256(raw),
                "counts": counts,
                "osm_base_timestamp": data.get("osm3s", {}).get("timestamp_osm_base"),
                "offline_input": bool(input_path),
                "request": data.get("_vmm_request"),
                "coverage_meaning": "truy vấn OSM hoàn tất, không phải kiểm kê mọi cơ sở thực tế",
            }
            record_coverage(
                conn,
                scope,
                source=source,
                layer=layer,
                period="snapshot",
                batch=batch,
                metadata=metadata,
                offline=bool(input_path),
            )
            report["layers"][layer] = metadata
        conn.execute("REFRESH MATERIALIZED VIEW area_stats")
        _write_report(a.out, report)
    print(f"Đã nạp OSM theo phường {a.ward_code}; báo cáo: {a.out}")


def _write_report(path: str | Path, value: object) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _read_osm(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data.get("elements"), list):
        raise ValueError("Cần bản xuất Overpass JSON có elements; không dùng GeoJSON ở lệnh này.")
    return data


def run_worldpop(a: argparse.Namespace) -> None:
    tif = Path(a.tif)
    if not tif.exists():
        raise SystemExit(
            f"Không thấy {tif}. Tải file WorldPop vào data/raw/ trước (xem pipelines/extract/worldpop.py)."
        )
    with common.connect() as conn:
        scope = ward_scope(conn, a.ward_code)
        units = conn.execute(
            "SELECT geo_code,name,ST_AsBinary(geom) FROM admin_units "
            "WHERE geo_code=%s AND level='xa_phuong' FOR SHARE",
            (a.ward_code,),
        ).fetchall()
        rows: list[tuple[str, str, int | None, str]] = []
        missing = []
        # Phạm vi chỉ có một phường; giữ rõ lý do thiếu thay vì lặng lẽ cộng nodata như 0.
        try:
            for code, name, pop, n_cells in worldpop_extract.populations(tif, units):
                rows.append((code, a.period, round(pop), worldpop_extract.QUALITY))
                print(f"{name}: ≈ {round(pop):,} người ({n_cells} ô, modeled)")
        except worldpop_extract.RasterCoverageError as error:
            rows = [(a.ward_code, a.period, None, str(error))]
            scope["status"] = "partial"
            missing.append(
                {
                    "cells_total": error.total,
                    "cells_valid": error.valid,
                    "available_cells_sum": error.available_sum,
                    "note": "Tổng ô có giá trị chỉ để chẩn đoán; không phải dân số toàn phường.",
                }
            )
            print(f"{a.ward_code}: population=null; {error}")
        common.ensure_sources(conn, ["worldpop"])
        population_load.replace_worldpop(conn, rows)
        scope["coverage_geom"] = scope["analysis_geom"]
        metadata = {
            "raster_file": tif.name,
            "sha256": _sha256(tif),
            "rows": rows,
            "missing_data": missing,
            "observation_status": "modeled",
            "geography_version": scope["geography_version"],
        }
        record_coverage(
            conn,
            scope,
            source="worldpop",
            layer="population",
            period=a.period,
            batch=uuid4().hex,
            metadata=metadata,
        )
        conn.execute("REFRESH MATERIALIZED VIEW area_stats")
        _write_report(a.out, metadata)


def run_population_template(a: argparse.Namespace) -> None:
    n = population_load.export_template(common.connect(), Path(a.out))
    print(f"Đã ghi {n} dòng vào {a.out} (mở bằng Excel, điền cột population/period/source_note)")


def run_population(a: argparse.Namespace) -> None:
    conn = common.connect()
    common.ensure_sources(conn, ["pop_manual"])
    ok, skipped = population_load.upsert_manual(conn, population_extract.read_csv(Path(a.csv)), a.status)
    common.refresh(conn)
    print(f"Đã nạp {ok} dòng, bỏ qua {skipped} dòng.")


def run_seed_demo(a: argparse.Namespace) -> None:
    conn = common.connect()
    n = seed_demo.seed(conn, parse_bbox(a.bbox))
    common.refresh(conn)
    print(
        f"Đã nạp dữ liệu DEMO ({n} khu). Nạp dữ liệu thật bằng `python -m pipelines.run osm` "
        "trước khi chụp ảnh nộp báo cáo."
    )


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        prog="python -m pipelines.run",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="source", required=True)
    bbox_default = os.getenv("BBOX") or None
    ward_default = os.getenv("WARD_CODE") or "00166"
    template_path = str(common.DATA_DIR / "population_template.csv")

    p = sub.add_parser("brands", help="nhận diện tag thương hiệu POI đã nạp; mặc định rollback")
    p.add_argument("input", nargs="?", default=str(common.RAW_DIR / "osm/poi_cau_giay.json"))
    p.add_argument("--ward-code", default=ward_default)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/brands-report.json"))
    p.set_defaults(func=run_brands)

    p = sub.add_parser("market-reports", help="chỉ tiêu báo cáo thứ cấp đã đối soát; mặc định rollback")
    p.add_argument("--catalog", default=str(market_extract.CATALOG))
    p.add_argument("--raw-dir", default=str(common.RAW_DIR / "market_reports"))
    p.add_argument("--apply", action="store_true")
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/market-insights-report.json"))
    p.set_defaults(func=run_market_reports)

    p = sub.add_parser("grid-indicators", help="Q/A/C và metadata nguồn; mặc định xem trước")
    p.add_argument("--ward-code", default=ward_default)
    p.add_argument("--grid-version", default="cg250-v1")
    p.add_argument("--period", default="2025")
    p.add_argument("--exclude-poi-id", action="append", default=[], help="OSM ID, có thể lặp")
    p.add_argument("--exclude-brand", action="append", default=[], help="thương hiệu, có thể lặp")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/grid-indicators-report.json"))
    p.set_defaults(func=run_grid_indicators)

    p = sub.add_parser("province-template", help="CSV mẫu dân số 34 tỉnh, số thập phân chuẩn")
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/population-province-template.csv"))
    p.set_defaults(func=run_province_template)
    p = sub.add_parser("province-population", help="dân số cấp tỉnh từ CSV/XLSX NSO; mặc định rollback")
    p.add_argument("input", nargs="?", default=str(common.RAW_DIR / "population/dan_so_34_tinh_2025.xlsx"))
    p.add_argument("--apply", action="store_true")
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/population-province-report.json"))
    p.set_defaults(func=run_province)

    p = sub.add_parser("grid", help="lưới 250 m và dân số theo ô; mặc định dry-run")
    p.add_argument("--ward-code", default=ward_default)
    p.add_argument("--grid-version", default="cg250-v1")
    p.add_argument(
        "--tif",
        default=os.getenv("WORLDPOP_TIF")
        or str(common.RAW_DIR / "population" / worldpop_extract.DEFAULT_TIF_NAME),
    )
    p.add_argument("--period", default="2025")
    p.add_argument("--skip-population", action="store_true")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/grid-import-report.json"))
    p.add_argument("--geojson", default=str(common.DATA_DIR / "processed/grid-cau-giay.geojson"))
    p.set_defaults(func=run_grid)

    p = sub.add_parser("admin", help="đối chiếu/nạp 34 tỉnh + Cầu Giấy + VN; mặc định rollback")
    p.add_argument("--raw-dir", default=str(common.RAW_DIR / "admin"))
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/admin-import-report.json"))
    p.add_argument("--apply", action="store_true", help="ghi DB sau khi đã xem báo cáo dry-run")
    p.add_argument("--repair-invalid", action="store_true", help="cho phép MakeValid có log")
    p.set_defaults(func=run_admin)

    p = sub.add_parser("osm", help="OpenStreetMap: ranh giới + điểm quan tâm")
    p.add_argument(
        "--bbox", default=bbox_default, help="south,west,north,east; mặc định envelope phường +800 m"
    )
    p.add_argument("--ward-code", default=ward_default)
    p.add_argument("--admin-level", default=os.getenv("ADMIN_LEVEL") or "6")
    p.add_argument("--probe", action="store_true", help="chỉ liệt kê admin_level có trong khung")
    p.add_argument("--skip-boundaries", action="store_true")
    p.add_argument("--skip-pois", action="store_true")
    p.add_argument("--skip-roads", action="store_true")
    p.add_argument("--scope-only", action="store_true", help="chỉ tính phạm vi, không tải/nạp")
    p.add_argument("--input", help="Overpass JSON đã tải; luôn ghi độ phủ partial")
    p.add_argument("--roads-input", help="Overpass JSON đường đã tải; luôn ghi độ phủ partial")
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/osm-import-report.json"))
    p.set_defaults(func=run_osm)

    p = sub.add_parser("worldpop", help="WorldPop: dân số ước tính theo xã/phường")
    p.add_argument(
        "--tif",
        default=os.getenv("WORLDPOP_TIF")
        or str(common.RAW_DIR / "population" / worldpop_extract.DEFAULT_TIF_NAME),
    )
    p.add_argument("--period", default="2025", help="năm của lớp WorldPop")
    p.add_argument("--ward-code", default=ward_default)
    p.add_argument("--out", default=str(common.DATA_DIR / "processed/worldpop-import-report.json"))
    p.set_defaults(func=run_worldpop)

    p = sub.add_parser("population-template", help="xuất CSV mẫu để điền dân số công bố")
    p.add_argument("--out", default=template_path)
    p.set_defaults(func=run_population_template)

    p = sub.add_parser("population", help="nạp dân số công bố từ CSV")
    p.add_argument("csv", nargs="?", default=template_path)
    p.add_argument("--status", default="observed", choices=["observed", "modeled"])
    p.set_defaults(func=run_population)

    p = sub.add_parser("seed-demo", help="dữ liệu DEMO ngẫu nhiên")
    p.add_argument("--bbox", default=bbox_default or DEFAULT_BBOX, help="south,west,north,east")
    p.set_defaults(func=run_seed_demo)

    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
