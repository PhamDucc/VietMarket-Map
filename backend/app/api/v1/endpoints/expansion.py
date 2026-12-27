"""Search and map the local reference catalogue independently of registered businesses."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query

from app.core.datafiles import ready
from app.repositories.market_sources import conditions, facets
from app.services.coverage_index import COVERAGE_INDEX, VIEWS
from app.services.expansion import INDEX, LAYERS, fold
from app.services.pois import BadRequest, parse_bbox
from app.services.position_audit import NUMBERED
from app.services.position_audit import audit as position_check

router = APIRouter(prefix="/expansion", tags=["expansion"])
Source = Literal["", "overture", "osm", "wemap", "other"]
YEAR = Query("", pattern="^([0-9]{4}|none)?$")
OUTLETS = {
    "outlets": "Tất cả điểm kinh doanh",
    "outlet_food": "Điểm gộp · Ăn uống",
    "outlet_retail": "Điểm gộp · Bán lẻ và tiện ích",
    "outlet_business": "Điểm gộp · Danh bạ và dịch vụ",
}
FIELDS = """id,batch,layer,category,subtype,name,address,ward,ward_name,lon,lat,score,
confidence,method,source,license,observed,unit,price,upper_price,area,accuracy,source_id,verified"""


@contextmanager
def catalogue(coverage: bool = False, outlets: bool = False) -> Iterator[sqlite3.Connection]:
    path = COVERAGE_INDEX if coverage else INDEX
    if outlets:
        path = INDEX.with_name("outlets.sqlite")
    if not ready(path).is_file():
        raise HTTPException(503, "Chưa nạp các gói dữ liệu thị trường.")
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            yield db
    except sqlite3.Error as exc:
        raise HTTPException(503, "Không đọc được bộ dữ liệu thị trường.") from exc


@router.get("/summary")
def summary() -> dict[str, Any]:
    if not ready(INDEX).is_file():
        return {"available": False}
    with catalogue() as db:
        row = db.execute("SELECT payload FROM stats").fetchone()
        if not row:
            raise HTTPException(503, "Thiếu thông tin gói dữ liệu.")
        payload = json.loads(row[0])
        reviews = [
            dict(r)
            for r in db.execute("SELECT batch,site_id,warning FROM reviews ORDER BY warning DESC,site_id")
        ]
        if ready(COVERAGE_INDEX).is_file():
            try:
                with catalogue(True) as snapshot:
                    raw = snapshot.execute("SELECT payload FROM stats").fetchone()
                    if raw:
                        coverage = json.loads(raw[0])
                        if coverage.get("version") == 1:
                            if "verified" in coverage and isinstance(coverage.get("views"), list):
                                quality = position_check(snapshot)
                                coverage["quality"] = quality
                                coverage["views"].append(
                                    dict(
                                        key="numbered",
                                        label="Đã duyệt hoặc khớp địa chỉ",
                                        total=quality["numbered"],
                                        points=quality["numbered"],
                                    )
                                )
                                if coverage.get("improved"):
                                    n = coverage["improved"]
                                    coverage["views"].append(
                                        dict(
                                            key="improved",
                                            label="Mốc đã nâng cấp theo địa chỉ",
                                            points=n,
                                            total=n,
                                        )
                                    )
                                count = coverage["verified"]
                                coverage["views"].append(
                                    dict(
                                        key="approved",
                                        label="Doanh nghiệp đã duyệt tọa độ",
                                        total=count,
                                        points=count,
                                    )
                                )
                            payload["coverage"] = coverage
            except (HTTPException, ValueError, AttributeError, TypeError):
                payload["coverage_error"] = True
        if ready(INDEX.with_name("outlets.sqlite")).exists():
            try:
                with catalogue(outlets=True) as combined:
                    obj = json.loads(combined.execute("select payload from stats").fetchone()[0])
                    obj["views"] = [
                        dict(
                            key=k,
                            label=v,
                            points=obj["total"] if k == "outlets" else obj["sectors"].get(k[7:], 0),
                        )
                        for k, v in OUTLETS.items()
                    ]
                    payload["outlets"] = obj
            except (ValueError, TypeError, KeyError, AttributeError, HTTPException):
                payload["outlet_error"] = True
        audit = ready(INDEX.with_name("alley_audit.json"))
        if audit.is_file():
            try:
                lanes = json.loads(audit.read_text("utf8"))
                if lanes.get("version") == 1 and isinstance(lanes.get("rows"), list):
                    payload["alleys"] = lanes
            except (OSError, ValueError, AttributeError):
                payload["alley_error"] = True
        return {**payload, "available": True, "reviews": reviews}


def clusters(
    db: sqlite3.Connection, where: str, values: list[Any], bounds: tuple[float, float, float, float]
) -> list[dict[str, Any]]:
    w, s, e, n = bounds
    # Aggregated centres are for zooming only and never stand in for point coordinates.
    sql = f"""SELECT avg(lon) AS lon,avg(lat) AS lat,count(*) AS count FROM records
            WHERE {where}
            GROUP BY min(17,CAST((lon-?)*18/? AS INTEGER)),min(13,CAST((lat-?)*14/? AS INTEGER))"""
    return [dict(r) for r in db.execute(sql, [*values, w, e - w, s, n - s])]


def scope(layer: str) -> tuple[bool, bool, list[str], list[Any]]:
    """Lớp nằm ở chỉ mục nào (danh bạ, điểm gộp hay gói mở rộng) và điều kiện chọn lớp đó."""
    offline = layer in VIEWS or layer in ("approved", "numbered", "improved")
    outlets = layer in OUTLETS
    if layer not in LAYERS and not offline and not outlets:
        raise HTTPException(422, "Lớp dữ liệu không hợp lệ.")
    terms = ["layer=?"]
    args: list[Any] = [layer]
    if outlets:
        terms, args = (["1=1"], []) if layer == "outlets" else (["sector=?"], [layer[7:]])
    elif layer == "improved":
        terms, args = ["layer IN ('base','additional') AND method='preferred'"], []
    elif layer == "numbered":
        terms, args = [NUMBERED], []
    elif layer == "approved":
        terms = ["layer='base' AND method='V' AND verified=1"]
        args = []
    elif layer == "coverage":
        terms = ["layer IN ('base','additional')"]
        args = []
    elif layer == "consensus":
        terms = ["layer='additional' AND method='consensus'"]
        args = []
    elif layer == "proximity":
        terms = [
            "layer='additional' AND method IN ('village','corridor','bracket','nearby','junction','linear','street_cluster','lane_cluster','sequence','settlement','project','frontage','local_road','parent','adjacent')"
        ]
        args = []
    return offline, outlets, terms, args


@router.get("/facets")
def layer_facets(
    layer: str = Query("business", max_length=24), source: Source = "", year: str = YEAR
) -> dict[str, Any]:
    """Nguồn và năm có trong một lớp, dùng cho hai ô lọc; mỗi ô đếm theo lựa chọn của ô kia."""
    offline, outlets, terms, args = scope(layer)
    with catalogue(offline, outlets) as db:
        return {"layer": layer, **facets(db, terms, args, source, year)}


@router.get("")
def search(
    layer: str = Query("business", max_length=24),
    q: str = Query("", max_length=100),
    ward: str = Query("", pattern="^([0-9]{5})?$"),
    min_score: float = Query(0, ge=0, le=1),
    batch: int = Query(0, ge=0, le=2),
    source: Source = "",
    year: str = YEAR,
    bbox: str | None = Query(None, max_length=140),
    limit: int | None = Query(None, ge=1, le=300),
    offset: int = Query(0, ge=0, le=200000),
    record_id: str = Query("", max_length=100),
) -> dict[str, Any]:
    offline, outlets, terms, args = scope(layer)
    if layer == "economy" and (ward or min_score or bbox):
        raise HTTPException(422, "Chỉ tiêu thành phố không phân bổ theo phường, tọa độ hay điểm tin cậy.")
    try:
        bounds = parse_bbox(bbox)
    except BadRequest as exc:
        raise HTTPException(422, str(exc)) from exc
    if term := fold(q):
        terms.append("instr(search,?)>0")
        args.append(term)
    for sql, value in [("ward=?", ward), ("batch=?", batch), ("score>=?", min_score), ("id=?", record_id)]:
        if value:
            terms.append(sql)
            args.append(value)
    more, values = conditions(source, year)
    terms += more
    args += values
    if bounds:
        w, s, e, n = bounds
        terms.append("lon BETWEEN ? AND ? AND lat BETWEEN ? AND ?")
        args.extend([w, e, s, n])
    where = " AND ".join(terms)
    with catalogue(offline, outlets) as db:
        total, points = db.execute(f"SELECT count(*),count(lon) FROM records WHERE {where}", args).fetchone()
        result: dict[str, Any] = dict(
            total=total, points=points, layer=layer, clusters=[], items=[], has_more=False
        )
        if outlets:
            result["positions"] = db.execute(
                f"SELECT count(*) FROM (SELECT DISTINCT lon,lat FROM records WHERE {where})", args
            ).fetchone()[0]
        if bounds and total > 300:
            result["clusters"] = clusters(db, where, args, bounds)
            return result
        limit = limit or (300 if bounds else 25)
        fields = (
            (
                "id,batch,layer,category,subtype,name,address,ward,ward_name,lon,lat,score,method,source,license,"
                "observed,source_id,verified,reference_name,reference_address"
            )
            if offline
            else FIELDS
        )
        if (
            offline
            and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='changes'").fetchone()
        ):
            fields += ", (SELECT distance_m FROM changes c WHERE c.id=records.id) AS shift_m, (SELECT old_method FROM changes c WHERE c.id=records.id) AS previous_method"
        order = "score DESC,id" if offline else "id"
        if outlets:
            fields = "id,batch,layer,category,subtype,name,address,ward,ward_name,lon,lat,score,method,source,license,observed,source_id,verified,sector"
        sql = f"SELECT {fields} FROM records WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?"
        for row in db.execute(sql, [*args, limit, offset]):
            item = dict(row)
            item["verified"] = bool(
                (offline or outlets)
                and row["layer"] == "base"
                and row["method"] == "V"
                and row["verified"] == 1
            )
            if outlets:
                item.update(layer=layer, group=row["layer"])
            if offline:
                item.update(layer=layer, group=row["layer"], site_id=row["id"])
            result["items"].append(item)
        result["has_more"] = offset + len(result["items"]) < total
        return result
