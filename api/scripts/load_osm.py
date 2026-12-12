"""Nạp ranh giới xã/phường và điểm quan tâm từ OpenStreetMap (Overpass API).

Chạy:  docker compose exec api python -m scripts.load_osm --probe      (xem cấp hành chính có trong khung)
       docker compose exec api python -m scripts.load_osm              (nạp thật)
"""
import argparse
import collections
import datetime
import os
import sys
import time

import requests
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.ops import polygonize, unary_union

from .common import clear_source, connect, ensure_sources, refresh

ENDPOINTS = [os.getenv("OVERPASS_URL", "https://overpass-api.de/api/interpreter"),
             "https://overpass.kumi.systems/api/interpreter"]
HEADERS = {"User-Agent": "VietMarketMap-student-project/0.2 (github.com; contact: nhom4)"}


def overpass(query):
    last = None
    for url in ENDPOINTS:
        for attempt in range(2):
            try:
                r = requests.post(url, data={"data": query}, headers=HEADERS, timeout=300)
                r.raise_for_status()
                return r.json()
            except Exception as e:  # noqa: BLE001
                last = e
                print(f"  ! {url} lỗi ({e}); thử lại...", file=sys.stderr)
                time.sleep(5)
    raise SystemExit(f"Không gọi được Overpass: {last}")


def relation_to_multipolygon(rel):
    outer, inner = [], []
    for m in rel.get("members", []):
        if m.get("type") != "way" or not m.get("geometry"):
            continue
        line = LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
        if len(line.coords) < 2:
            continue
        (inner if m.get("role") == "inner" else outer).append(line)
    if not outer:
        return None
    polys = list(polygonize(unary_union(outer)))
    if not polys:
        return None
    geom = unary_union(polys)
    if inner:
        holes = list(polygonize(unary_union(inner)))
        if holes:
            geom = geom.difference(unary_union(holes))
    geom = geom.buffer(0)
    if geom.is_empty:
        return None
    if isinstance(geom, Polygon):
        geom = MultiPolygon([geom])
    elif not isinstance(geom, MultiPolygon):
        polys = [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon)]
        if not polys:
            return None
        geom = MultiPolygon(polys)
    return geom


def parse_boundaries(data, bbox):
    s, w, n, e = bbox
    out = []
    for el in data.get("elements", []):
        if el.get("type") != "relation":
            continue
        tags = el.get("tags", {})
        name = tags.get("name:vi") or tags.get("name")
        geom = relation_to_multipolygon(el)
        if not name or geom is None:
            continue
        c = geom.representative_point()
        if not (w <= c.x <= e and s <= c.y <= n):
            continue  # bỏ địa bàn chỉ chạm khung
        out.append({"geo_code": f"OSM-R{el['id']}", "name": name, "geom": geom})
    return out


def categorize(tags):
    amenity = tags.get("amenity")
    if amenity == "cafe":
        return "cafe"
    if amenity in ("school", "university", "college"):
        return "education"
    if "office" in tags:
        return "office"
    if tags.get("highway") == "bus_stop":
        return "transit"
    if tags.get("railway") in ("station", "halt"):
        return "transit"
    return None


def parse_pois(data):
    out = {}
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        cat = categorize(tags)
        if not cat:
            continue
        if el["type"] == "node":
            lat, lon = el.get("lat"), el.get("lon")
        else:
            c = el.get("center") or {}
            lat, lon = c.get("lat"), c.get("lon")
        if lat is None or lon is None:
            continue
        out[f"{el['type']}/{el['id']}"] = (tags.get("name:vi") or tags.get("name"), cat, lon, lat)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", default=os.getenv("BBOX", "20.93,105.72,21.06,105.88"),
                    help="south,west,north,east")
    ap.add_argument("--admin-level", default=os.getenv("ADMIN_LEVEL", "8"))
    ap.add_argument("--probe", action="store_true", help="chỉ liệt kê admin_level có trong khung")
    ap.add_argument("--skip-boundaries", action="store_true")
    ap.add_argument("--skip-pois", action="store_true")
    a = ap.parse_args()
    bbox = tuple(float(x) for x in a.bbox.split(","))
    bb = ",".join(str(x) for x in bbox)

    if a.probe:
        data = overpass(f'[out:json][timeout:120];rel["boundary"="administrative"]({bb});out tags;')
        by = collections.defaultdict(list)
        for el in data["elements"]:
            t = el.get("tags", {})
            by[t.get("admin_level", "?")].append(t.get("name", "?"))
        for lvl in sorted(by):
            print(f"admin_level={lvl}: {len(by[lvl])} địa bàn, ví dụ: {', '.join(by[lvl][:4])}")
        print("\nChọn cấp có tên xã/phường rồi chạy lại với --admin-level N")
        return

    conn = connect()
    ensure_sources(conn, ["osm_boundaries", "osm_pois"])
    today = datetime.date.today().isoformat()

    if not a.skip_boundaries:
        print(f"Tải ranh giới admin_level={a.admin_level} trong khung {bb} ...")
        data = overpass(f'[out:json][timeout:240];rel["boundary"="administrative"]'
                        f'["admin_level"="{a.admin_level}"]({bb});out geom;')
        units = parse_boundaries(data, bbox)
        if not units:
            raise SystemExit("Không có địa bàn nào. Chạy --probe để xem admin_level đúng.")
        clear_source(conn, "demo")
        with conn.cursor() as cur:
            for u in units:
                cur.execute(
                    """INSERT INTO admin_units (geo_code,name,level,geography_version,source_id,geom)
                       VALUES (%s,%s,'xa_phuong',%s,'osm_boundaries',
                               ST_Multi(ST_SetSRID(ST_GeomFromText(%s),4326)))
                       ON CONFLICT (geo_code) DO UPDATE SET name=EXCLUDED.name,
                         geography_version=EXCLUDED.geography_version, geom=EXCLUDED.geom""",
                    (u["geo_code"], u["name"], f"OSM-{today}", u["geom"].wkt))
            cur.execute("DELETE FROM admin_units WHERE source_id='osm_boundaries' AND NOT (geo_code = ANY(%s))",
                        ([u["geo_code"] for u in units],))
        conn.commit()
        print(f"  -> {len(units)} xã/phường")

    if not a.skip_pois:
        print("Tải điểm quan tâm (quán cà phê, trường, văn phòng, giao thông) ...")
        q = f"""[out:json][timeout:240];
(
  nwr["amenity"="cafe"]({bb});
  nwr["amenity"~"^(school|university|college)$"]({bb});
  nwr["office"]({bb});
  node["highway"="bus_stop"]({bb});
  nwr["railway"~"^(station|halt)$"]({bb});
);
out center tags;"""
        pois = parse_pois(overpass(q))
        clear_source(conn, "demo")
        with conn.cursor() as cur:
            cur.execute("DELETE FROM pois WHERE source_id='osm_pois'")
            cur.executemany(
                """INSERT INTO pois (osm_id,name,category,geom,source_id,observed_at)
                   VALUES (%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326),'osm_pois',CURRENT_DATE)
                   ON CONFLICT (osm_id) DO NOTHING""",
                [(k, v[0], v[1], v[2], v[3]) for k, v in pois.items()])
        conn.commit()
        cnt = collections.Counter(v[1] for v in pois.values())
        print(f"  -> {len(pois)} điểm: {dict(cnt)}")

    refresh(conn)
    print("Xong. Mở http://localhost:5173")


if __name__ == "__main__":
    main()
