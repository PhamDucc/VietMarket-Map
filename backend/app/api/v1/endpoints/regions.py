import csv
import json
import unicodedata
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.core.datafiles import ready
from app.db.session import query
from app.schemas.regions import ProfileOut
from app.services import regions as svc
from pipelines.load.common import DATA_DIR

router = APIRouter(prefix="/regions", tags=["regions"])


@router.get("", summary="Danh sách địa bàn và ranh giới (GeoJSON)")
def list_regions(
    level: str | None = Query(None, description="cấp hành chính, ví dụ xa_phuong"),
    parent: str | None = Query(None, description="mã địa bàn cấp cha"),
) -> dict[str, Any]:
    return svc.feature_collection(level, parent)


@router.get("/{geo_code}/profile", response_model=ProfileOut, summary="Hồ sơ một địa bàn")
def region_profile(geo_code: str) -> dict[str, Any]:
    r = svc.profile(geo_code)
    if not r:
        raise HTTPException(404, "Không tìm thấy địa bàn")
    return r


@router.get("/coverage", summary="Kiểm tra độ phủ của các lớp theo xã, phường")
def coverage() -> dict[str, Any]:
    rows = query("""
       SELECT a.geo_code,a.name,o.area_km2,o.population,o.pop_source,o.pop_period,o.pop_status,
         o.n_poi,o.n_verified AS verified_pois,
         (SELECT count(*) FROM road_segments t WHERE ST_Intersects(a.geom,t.geom)) AS roads_touching,
         (SELECT count(*) FROM company_locations c WHERE c.ward_code=a.geo_code AND c.review='verified'
           AND ST_Contains(a.geom,c.geom)) AS verified_sites
       FROM admin_units a JOIN area_overview o USING(geo_code)
       WHERE a.level='xa_phuong' AND a.parent_code='01' AND a.geography_version='VN-2025'
       ORDER BY a.geo_code""")
    return {
        "wards": len(rows),
        "with_population": sum(r["population"] is not None for r in rows),
        "with_pois": sum(r["n_poi"] > 0 for r in rows),
        "with_roads": sum(r["roads_touching"] > 0 for r in rows),
        "with_verified_sites": sum(r["verified_sites"] > 0 for r in rows),
        "note": "Số 0 có thể do lớp chưa được thu thập. Một đường có thể giao nhiều xã, phường.",
        "results": rows,
    }


def _fold(value: str) -> str:
    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
            if not unicodedata.combining(c)
        ).split()
    )


@router.get("/aliases")
def legacy_names(q: str = Query(min_length=2, max_length=100)) -> dict[str, Any]:
    key = _fold(q)
    if len(key) < 2:
        raise HTTPException(422, "Tên cũ quá ngắn")
    try:
        with ready(DATA_DIR / "exports/hanoi/ten_cu_tham_khao.csv").open(encoding="utf-8-sig") as f:
            rows: list[dict[str, Any]] = [
                {
                    "former": r["don_vi_cu"],
                    "district": r["cap_huyen_cu"],
                    "ward": r["ma_xa_goi_y"],
                    "evidence_sites": int(r["so_ho_so"]),
                    "version": r["phien_ban"],
                }
                for r in csv.DictReader(f)
                if key in _fold(r["don_vi_cu"] + " " + r["cap_huyen_cu"]) and r["phien_ban"] == "VN-2025"
            ]
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        crosswalk = ready(DATA_DIR / "exports/hanoi/ward_crosswalk.json")
        if not crosswalk.is_file():
            raise HTTPException(503, "Kiểm tra tệp tên cũ Hà Nội") from exc
        try:
            aliases = json.loads(crosswalk.read_text(encoding="utf-8-sig"))["suggestions"]
            rows = [
                dict(
                    former=label.partition("|")[0],
                    district=label.partition("|")[2],
                    ward=code,
                    evidence_sites=None,
                    version="VN-2025",
                )
                for label, code in aliases.items()
                if key in _fold(label.replace("|", " "))
            ]
        except (OSError, ValueError, KeyError, AttributeError) as err:
            raise HTTPException(503, "Không đọc được bộ đối chiếu địa danh.") from err
    return {
        "results": rows,
        "requires_confirmation": True,
        "ambiguous": len({r["ward"] for r in rows}) > 1,
        "note": "Tên cũ suy ra từ hồ sơ, cần đối chiếu trước khi chọn.",
    }


@router.get("/alley-entrances")
def alley_entrances(site_id: str = Query(min_length=1, max_length=100)) -> dict[str, Any]:
    try:
        raw = json.loads(ready(DATA_DIR / "exports/hanoi/Loi_vao_ngo.geojson").read_text("utf-8-sig"))
        features = []
        for f in raw["features"]:
            p = f["properties"]
            if (
                site_id in p["site_ids"]
                and p["precision"] == "alley_entrance_only"
                and f["geometry"]["type"] == "Point"
            ):
                features.append(
                    {
                        "type": "Feature",
                        "geometry": f["geometry"],
                        "properties": {
                            "site_id": site_id,
                            "label": p["label"],
                            "ward_code": p["ward_code"],
                            "verified": False,
                            "precision": "alley_entrance_only",
                            "attribution": "© OpenStreetMap contributors, ODbL 1.0",
                        },
                    }
                )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "Kiểm tra tệp lối vào ngõ Hà Nội") from exc
    return {
        "type": "FeatureCollection",
        "features": features,
        "note": "Lối vào chỉ dùng định hướng. Không dùng làm điểm trụ sở.",
    }
