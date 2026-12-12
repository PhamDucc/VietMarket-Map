from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import cache, db
from .scoring import DEFAULT_WEIGHTS, LABELS, rank_with_sensitivity


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.open_pool()
    yield
    db.close_pool()


app = FastAPI(title="VietMarket Map API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

CATEGORIES = ["cafe", "education", "office", "transit"]


def _overview_rows(codes=None):
    rows = db.query("SELECT * FROM area_overview ORDER BY name")
    if codes:
        rows = [r for r in rows if r["geo_code"] in set(codes)]
    return rows


@app.get("/health")
def health():
    db.query_one("SELECT 1 AS ok")
    return {"status": "ok"}


@app.get("/meta")
def meta():
    cached = cache.get("meta")
    if cached:
        return cached
    r = db.query_one("""
        SELECT (SELECT count(*) FROM admin_units)::int AS n_areas,
               (SELECT count(*) FROM pois)::int AS n_pois,
               EXISTS (SELECT 1 FROM admin_units WHERE source_id = 'demo')
                 OR EXISTS (SELECT 1 FROM indicator_values WHERE observation_status = 'demo') AS has_demo,
               (SELECT count(*) FROM indicator_values WHERE indicator_id = 'population')::int AS n_population""")
    r["sources"] = db.query("SELECT source_id, name, license, geo_level, url, note FROM sources ORDER BY source_id")
    r["weights"] = DEFAULT_WEIGHTS
    r["weight_labels"] = LABELS
    cache.set("meta", r, 60)
    return r


@app.get("/areas")
def areas():
    """GeoJSON ranh giới + chỉ số để tô màu bản đồ."""
    cached = cache.get("areas")
    if cached:
        return cached
    rows = db.query("""
        SELECT o.*, ST_AsGeoJSON(ST_SimplifyPreserveTopology(a.geom, 0.00003))::json AS geometry
        FROM area_overview o JOIN admin_units a USING (geo_code)""")
    feats = []
    for r in rows:
        geom = r.pop("geometry")
        area = r["area_km2"] or 0
        r["cafe_density"] = r["n_cafe"] / area if area else None
        r["anchor_density"] = (r["n_education"] + r["n_office"] + r["n_transit"]) / area if area else None
        feats.append({"type": "Feature", "geometry": geom, "properties": r})
    out = {"type": "FeatureCollection", "features": feats}
    cache.set("areas", out, 120)
    return out


@app.get("/areas/{geo_code}")
def area_profile(geo_code: str):
    key = f"area:{geo_code}"
    cached = cache.get(key)
    if cached:
        return cached
    r = db.query_one("SELECT * FROM area_overview WHERE geo_code = %s", (geo_code,))
    if not r:
        raise HTTPException(404, "Không tìm thấy địa bàn")
    notes = []
    if r["population"] is None:
        notes.append("Chưa có dữ liệu dân số cho địa bàn này.")
    elif r["pop_status"] == "demo":
        notes.append("Dân số là dữ liệu demo, không dùng để kết luận.")
    elif r["pop_status"] == "modeled":
        notes.append("Dân số là ước tính từ mô hình, không phải số kiểm đếm.")
    if r["demand_index"] is None:
        notes.append("Chưa có khảo sát nhu cầu khách hàng.")
    if r["n_poi"] and r["n_verified"] == 0:
        notes.append("Điểm bán lấy từ dữ liệu mở và chưa xác minh thực địa; có thể thiếu cửa hàng chưa được nhập.")
    area = r["area_km2"] or 0
    r["cafe_density"] = r["n_cafe"] / area if area else None
    r["notes"] = notes
    r["sources"] = db.query("""
        SELECT DISTINCT s.source_id, s.name, s.license, s.geo_level, s.url FROM sources s
        WHERE s.source_id IN (SELECT source_id FROM admin_units WHERE geo_code = %s)
           OR s.source_id IN (SELECT source_id FROM indicator_values WHERE geo_code = %s)
           OR s.source_id IN (SELECT p.source_id FROM pois p JOIN admin_units a
                              ON ST_Contains(a.geom, p.geom) WHERE a.geo_code = %s)""",
                         (geo_code, geo_code, geo_code))
    cache.set(key, r, 300)
    return r


@app.get("/pois")
def pois(bbox: Optional[str] = Query(None, description="west,south,east,north"),
         category: Optional[str] = None, limit: int = Query(8000, le=20000)):
    where, params = ["true"], []
    if bbox:
        try:
            w, s, e, n = [float(x) for x in bbox.split(",")]
        except ValueError:
            raise HTTPException(400, "bbox phải dạng west,south,east,north")
        where.append("geom && ST_MakeEnvelope(%s,%s,%s,%s,4326)")
        params += [w, s, e, n]
    if category:
        cats = [c for c in category.split(",") if c in CATEGORIES]
        where.append("category = ANY(%s)")
        params.append(cats)
    rows = db.query(f"""SELECT id, name, category, verified, source_id,
                               ST_X(geom) AS lng, ST_Y(geom) AS lat
                        FROM pois WHERE {' AND '.join(where)} LIMIT %s""", params + [limit])
    feats = [{"type": "Feature",
              "geometry": {"type": "Point", "coordinates": [r["lng"], r["lat"]]},
              "properties": {"id": r["id"], "name": r["name"], "category": r["category"],
                             "verified": r["verified"], "source_id": r["source_id"]}} for r in rows]
    return {"type": "FeatureCollection", "features": feats}


@app.get("/search")
def search(q: str = Query(..., min_length=1), limit: int = 8):
    """Tìm địa bàn theo tên, không phân biệt dấu."""
    rows = db.query("""
        SELECT geo_code, name, lng, lat FROM area_overview
        WHERE unaccent(lower(name)) LIKE '%%' || unaccent(lower(%s)) || '%%'
        ORDER BY (unaccent(lower(name)) LIKE unaccent(lower(%s)) || '%%') DESC, name
        LIMIT %s""", (q.strip(), q.strip(), limit))
    return {"results": rows}


class RegionIn(BaseModel):
    polygon: dict = Field(..., description="GeoJSON geometry kiểu Polygon")


@app.post("/regions/count")
def region_count(body: RegionIn):
    g = body.polygon
    if g.get("type") != "Polygon" or not g.get("coordinates"):
        raise HTTPException(400, "Cần một Polygon GeoJSON")
    import json
    gj = json.dumps(g)
    counts = db.query("""
        WITH g AS (SELECT ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)) AS geom)
        SELECT p.category, count(*)::int AS n FROM pois p, g
        WHERE ST_Intersects(p.geom, g.geom) GROUP BY p.category""", (gj,))
    pop = db.query_one("""
        WITH g AS (SELECT ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)) AS geom)
        SELECT sum(o.population * ST_Area(ST_Intersection(a.geom, g.geom)::geography)
                   / NULLIF(ST_Area(a.geom::geography), 0))::float8 AS pop_est,
               count(*) FILTER (WHERE o.population IS NULL)::int AS n_missing,
               count(*)::int AS n_wards,
               ST_Area(g.geom::geography)::float8 / 1e6 AS area_km2
        FROM g JOIN admin_units a ON ST_Intersects(a.geom, g.geom) AND NOT ST_Touches(a.geom, g.geom)
        JOIN area_overview o USING (geo_code)
        GROUP BY g.geom""", (gj,))
    by_cat = {c: 0 for c in CATEGORIES}
    by_cat.update({r["category"]: r["n"] for r in counts})
    return {
        "counts": by_cat,
        "area_km2": pop["area_km2"] if pop else None,
        "population_estimate": pop["pop_est"] if pop else None,
        "population_note": ("Ước tính theo tỷ lệ diện tích giao với từng phường, không phải số kiểm đếm"
                            + ("; một số phường chưa có dữ liệu dân số nên con số thấp hơn thực tế"
                               if pop and pop["n_missing"] else "")),
        "wards_touched": pop["n_wards"] if pop else 0,
    }


class RankIn(BaseModel):
    weights: dict[str, float] = Field(default_factory=dict)
    codes: Optional[list[str]] = None


@app.post("/rank")
def rank(body: RankIn):
    weights = {k: max(0.0, v) for k, v in body.weights.items() if k in DEFAULT_WEIGHTS}
    rows = _overview_rows(body.codes)
    if not rows:
        return {"weights": {**DEFAULT_WEIGHTS, **weights}, "results": []}
    results = rank_with_sensitivity(rows, weights)
    return {"weights": {**DEFAULT_WEIGHTS, **weights}, "labels": LABELS,
            "disclaimer": "Công thức thử nghiệm, chưa được xác thực. Điểm cao + độ tin cậy thấp nghĩa là cần khảo sát tiếp.",
            "results": results}
