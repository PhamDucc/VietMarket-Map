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
import os
from pathlib import Path

from pipelines.extract import osm as osm_extract
from pipelines.extract import population as population_extract
from pipelines.extract import worldpop as worldpop_extract
from pipelines.load import common, seed_demo
from pipelines.load import osm as osm_load
from pipelines.load import population as population_load
from pipelines.transform import osm as osm_transform

DEFAULT_BBOX = "20.93,105.72,21.06,105.88"


def parse_bbox(s: str) -> osm_extract.Bbox:
    south, west, north, east = (float(x) for x in s.split(","))
    return (south, west, north, east)


def run_osm(a: argparse.Namespace) -> None:
    bbox = parse_bbox(a.bbox)
    if a.probe:
        data = osm_extract.probe_admin_levels(bbox)
        by = collections.defaultdict(list)
        for el in data["elements"]:
            t = el.get("tags", {})
            by[t.get("admin_level", "?")].append(t.get("name", "?"))
        for lvl in sorted(by):
            print(f"admin_level={lvl}: {len(by[lvl])} địa bàn, ví dụ: {', '.join(by[lvl][:4])}")
        print("\nChọn cấp có tên xã/phường rồi chạy lại với --admin-level N")
        return

    units = []
    pois = {}
    if not a.skip_boundaries:
        print(f"Tải ranh giới admin_level={a.admin_level} trong khung {a.bbox} ...")
        units = osm_transform.parse_boundaries(osm_extract.fetch_boundaries(bbox, a.admin_level), bbox)
        if not units:
            raise SystemExit("Không có địa bàn nào. Chạy với --probe để xem admin_level đúng.")
        print(f"  -> {len(units)} xã/phường")
    if not a.skip_pois:
        print("Tải điểm quan tâm (quán cà phê, trường, văn phòng, giao thông) ...")
        pois = osm_transform.parse_pois(osm_extract.fetch_pois(bbox))
        if not pois:
            raise SystemExit("Không nhận được điểm. Giữ nguyên dữ liệu cũ.")
        cnt = collections.Counter(v[1] for v in pois.values())
        print(f"  -> {len(pois)} điểm: {dict(cnt)}")
    with common.connect() as conn:
        common.ensure_sources(conn, ["osm_boundaries", "osm_pois"])
        if units:
            osm_load.load_boundaries(conn, units)
        if pois:
            osm_load.load_pois(conn, pois)
        common.refresh(conn)
    print("Xong. Tải lại trang http://localhost:8000")


def run_worldpop(a: argparse.Namespace) -> None:
    tif = Path(a.tif)
    if not tif.exists():
        raise SystemExit(
            f"Không thấy {tif}. Tải file WorldPop vào data/raw/ trước (xem pipelines/extract/worldpop.py)."
        )
    conn = common.connect()
    common.ensure_sources(conn, ["worldpop"])
    with conn.cursor() as cur:
        cur.execute(
            "SELECT geo_code, name, ST_AsBinary(geom) FROM admin_units "
            "WHERE level='xa_phuong' AND source_id <> 'demo' ORDER BY name"
        )
        units = cur.fetchall()
    if not units:
        raise SystemExit("Chưa có ranh giới xã/phường. Chạy `python -m pipelines.run osm` trước.")
    rows, total = [], 0.0
    for code, name, pop, n_cells in worldpop_extract.populations(tif, units):
        rows.append((code, a.period, round(pop), worldpop_extract.QUALITY))
        total += pop
        print(f"  {name:<28} {round(pop):>9,} người  ({n_cells} ô)")
    population_load.replace_worldpop(conn, rows)
    common.refresh(conn)
    print(
        f"Đã nạp dân số ước tính cho {len(rows)} xã/phường, tổng ≈ {round(total):,} người "
        f"(WorldPop {a.period}, nhãn 'ước tính')."
    )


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
    bbox_default = os.getenv("BBOX") or DEFAULT_BBOX
    template_path = str(common.DATA_DIR / "population_template.csv")

    p = sub.add_parser("osm", help="OpenStreetMap: ranh giới + điểm quan tâm")
    p.add_argument("--bbox", default=bbox_default, help="south,west,north,east")
    p.add_argument("--admin-level", default=os.getenv("ADMIN_LEVEL") or "8")
    p.add_argument("--probe", action="store_true", help="chỉ liệt kê admin_level có trong khung")
    p.add_argument("--skip-boundaries", action="store_true")
    p.add_argument("--skip-pois", action="store_true")
    p.set_defaults(func=run_osm)

    p = sub.add_parser("worldpop", help="WorldPop: dân số ước tính theo xã/phường")
    p.add_argument(
        "--tif", default=os.getenv("WORLDPOP_TIF") or str(common.RAW_DIR / worldpop_extract.DEFAULT_TIF_NAME)
    )
    p.add_argument("--period", default="2025", help="năm của lớp WorldPop")
    p.set_defaults(func=run_worldpop)

    p = sub.add_parser("population-template", help="xuất CSV mẫu để điền dân số công bố")
    p.add_argument("--out", default=template_path)
    p.set_defaults(func=run_population_template)

    p = sub.add_parser("population", help="nạp dân số công bố từ CSV")
    p.add_argument("csv", nargs="?", default=template_path)
    p.add_argument("--status", default="observed", choices=["observed", "modeled"])
    p.set_defaults(func=run_population)

    p = sub.add_parser("seed-demo", help="dữ liệu DEMO ngẫu nhiên")
    p.add_argument("--bbox", default=bbox_default, help="south,west,north,east")
    p.set_defaults(func=run_seed_demo)

    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
