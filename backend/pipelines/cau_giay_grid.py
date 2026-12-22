"""Export a clipped 250 m grid and a separate, name-based cafe holdout. No online requests."""

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from pipelines.load.common import connect

CREDIT = "© OpenStreetMap contributors, ODbL 1.0 · https://www.openstreetmap.org/copyright"
CHAINS = r"^(highlands( coffee)?|phuc long|the coffee house|cong ca phe|starbucks|aha cafe|ca phe aha|phe la)([^a-z0-9]|$)"
SQL = """
WITH ward AS MATERIALIZED (
    SELECT geom, ST_Transform(geom,32648) AS boundary FROM admin_units
    WHERE geo_code='00166' AND level='xa_phuong' AND parent_code='01' AND geography_version='VN-2025'
), tiles AS (
    SELECT s.i,s.j, ST_Area(w.boundary) AS total_area,
           ST_CollectionExtract(ST_Intersection(s.geom,w.boundary),3) AS g
    FROM ward w CROSS JOIN LATERAL ST_SquareGrid(250,w.boundary) s
), local AS (
    SELECT p.osm_id,p.name,p.category,p.geom,ST_Transform(p.geom,32648) AS loc,
        CASE WHEN p.category='transit' OR coalesce(trim(p.name),'')='' THEN 'id:'||p.osm_id
             ELSE 'name:'||lower(trim(p.name)) END AS label,
        p.category='cafe' AND lower(unaccent(coalesce(trim(p.name),''))) ~ %s AS held
    FROM ward w JOIN pois p ON ST_Contains(w.geom,p.geom)
    WHERE p.source_id='osm_pois' AND p.category IN ('cafe','transit','education','market','office')
), clusters AS (
    SELECT *,ST_ClusterDBSCAN(loc,eps:=20,minpoints:=1) OVER(
        PARTITION BY category,label ORDER BY osm_id) AS cluster FROM local
), sites AS MATERIALIZED (
    SELECT DISTINCT ON(category,label,cluster) * FROM clusters ORDER BY category,label,cluster,osm_id
)
SELECT t.i,t.j,ST_Area(t.g) AS area_m2,t.total_area,ST_AsGeoJSON(ST_Transform(t.g,4326))::json AS shape,
    (SELECT count(*) FROM sites) AS expected,
    count(*) FILTER(WHERE s.category IN ('market','education','transit')) AS anchors,
    count(*) FILTER(WHERE s.category='office') AS offices,
    count(*) FILTER(WHERE s.category='cafe' AND NOT s.held) AS other_cafes,
    coalesce(json_agg(json_build_object('osm_id',s.osm_id,'name',s.name,
        'point',ST_AsGeoJSON(s.geom)::json) ORDER BY s.osm_id) FILTER(WHERE s.held),'[]') AS held
FROM tiles t LEFT JOIN sites s
    ON floor(ST_X(s.loc)/250)=t.i AND floor(ST_Y(s.loc)/250)=t.j
WHERE ST_Area(t.g)>0 GROUP BY t.i,t.j,t.g,t.total_area ORDER BY t.i,t.j
"""


def build(conn: psycopg.Connection) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(SQL, (CHAINS,)).fetchall()
    if not rows or not rows[0]["expected"]:
        raise ValueError("Load the VN-2025 Cau Giay ward and OSM POIs first")
    area = sum(r["area_m2"] for r in rows)
    if abs(area - rows[0]["total_area"]) > 0.1:
        raise ValueError("Grid area differs from ward area")
    cells = []
    checks = []
    totals: Counter[str] = Counter()
    for r in rows:
        cid = f"00166-{r['i']}-{r['j']}"
        counts = {k: r[k] for k in ("anchors", "offices", "other_cafes")}
        totals.update(counts)
        properties = dict(cell_id=cid, area_m2=r["area_m2"], population=None, **counts)
        cells.append(dict(type="Feature", geometry=r["shape"], properties=properties))
        for point in r["held"]:
            checks.append(
                dict(
                    type="Feature",
                    geometry=point["point"],
                    properties=dict(cell_id=cid, name=point["name"], osm_id=point["osm_id"], **counts),
                )
            )
    if sum(totals.values()) + len(checks) != rows[0]["expected"]:
        raise ValueError("Some observations were missed or assigned twice")
    report = dict(
        ward="00166",
        crs_for_grid="EPSG:32648",
        side_m=250,
        cells=len(cells),
        area_m2=area,
        observations=dict(totals),
        held_out=len(checks),
        held_in_cells_with_anchors=sum(f["properties"]["anchors"] > 0 for f in checks),
        area_share_with_anchors=sum(r["area_m2"] for r in rows if r["anchors"]) / area,
        method="Chỉ đối chiếu sự hiện diện của điểm giáo dục, chợ hoặc trạm. Tách mẫu tên chuỗi khỏi quán cạnh tranh. Không ước tính dân số theo ô. Mẫu nhỏ từ cùng nguồn OSM, chưa kiểm chứng doanh thu hoặc nhu cầu.",
        attribution=CREDIT,
    )
    return (
        dict(type="FeatureCollection", features=cells, attribution=CREDIT, boundaries="VPD 5.2.0"),
        dict(type="FeatureCollection", features=checks, attribution=CREDIT),
        report,
    )


def export(folder: Path) -> None:
    with connect() as conn:
        outputs = build(conn)
    folder.mkdir(exist_ok=True, parents=True)
    for name, data in zip(
        ("luoi_250m.geojson", "mau_chuoi.geojson", "doi_chieu_chuoi.json"), outputs, strict=True
    ):
        (folder / name).write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), "utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
