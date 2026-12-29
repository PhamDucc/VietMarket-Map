"""Comparable Hanoi ward indicators, optional aggregate orders and circular catchments."""

from typing import Any, Self

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.db.session import query
from app.services.market_area import WARD_SQL, Category, check_center, metrics
from app.services.market_insight import insights
from app.services.menu import prices
from app.services.order_validation import order_validation
from app.services.segments import segments
from app.services.supply import LABEL, Source, replace_supply, within


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Orders(Input):
    ward: str = Field(pattern=r"^[0-9]{5}$")
    orders: int = Field(ge=0, le=10**9, strict=True)


class Study(Input):
    supply: Source = Field("osm", exclude_if=lambda v: v == "osm")
    category: Category = "cafe"
    period: str | None = Field(None, pattern=r"^20\d\d-(0[1-9]|1[0-2])$")
    transactions: list[Orders] = Field(default_factory=list, max_length=126)
    price: int | None = Field(None, gt=0, le=10**8, strict=True)

    @model_validator(mode="after")
    def check_period(self) -> Self:
        if self.transactions and (
            not self.period or len({x.ward for x in self.transactions}) != len(self.transactions)
        ):
            raise ValueError("Use one month and one aggregate per ward")
        return self


class Site(Input):
    name: str = Field(min_length=1, max_length=64, pattern=r"^[^\x00-\x1f]+$")
    lng: float = Field(ge=104, le=107)
    lat: float = Field(ge=20, le=22)


class Comparison(Input):
    sites: list[Site] = Field(min_length=2, max_length=8)
    radius: int = Field(default=500, ge=100, le=3000, strict=True)
    supply: Source = Field("osm", exclude_if=lambda v: v == "osm")
    category: Category = "cafe"

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if len({(s.lng, s.lat) for s in self.sites}) != len(self.sites):
            raise ValueError("Duplicate locations")
        return self


def compare(plan: Comparison) -> list[dict[str, Any]]:
    for s in plan.sites:
        check_center(s.lng, s.lat)
    zones = query(
        """SELECT ST_AsGeoJSON(ST_Buffer(ST_SetSRID(ST_Point(x,y),4326)::geography,%s)::geometry)::json AS geometry
        FROM unnest(%s::float8[],%s::float8[]) WITH ORDINALITY AS pts(x,y,n) ORDER BY n""",
        (plan.radius, [s.lng for s in plan.sites], [s.lat for s in plan.sites]),
    )
    metrics(zones)
    for zone, site in zip(zones, plan.sites, strict=True):
        counts = zone.pop("counts")
        extra = within(zone.pop("geometry"), plan.supply, plan.category)
        zone["outlets"] = extra.get("outlets")
        if counts and "cafes" in extra:
            counts["cafe"] = extra["cafes"]
        pop = zone["population_estimate"]
        n = counts[plan.category] if counts else None
        zone.update(
            **site.model_dump(),
            competitors=n,
            per_10k=round(10000 * n / pop, 2) if pop and n is not None else None,
            segments=segments(plan.category, counts) if counts else None,
        )
    return zones


def observations(category: Category) -> list[dict[str, Any]]:
    return query(
        f"""WITH w AS MATERIALIZED ({WARD_SQL}), points AS (
        SELECT w.geo_code,p.category,p.osm_id,p.name,p.geom,count(*) OVER(PARTITION BY p.id) AS hits
        FROM w JOIN pois p ON ST_Contains(w.geom,p.geom) WHERE p.source_id='osm_pois'
      ), buckets AS (
        SELECT geo_code,category,count(*) n,
          jsonb_agg(osm_id ORDER BY osm_id) FILTER(WHERE category=%s AND osm_id IS NOT NULL) AS ids,
          md5(string_agg(coalesce(osm_id,'')||':'||coalesce(name,'')||':'||ST_AsText(geom),'|' ORDER BY osm_id,name,ST_AsText(geom))) fingerprint
        FROM points WHERE hits=1 GROUP BY geo_code,category
      ), summary AS (
        SELECT geo_code,jsonb_object_agg(category,n) AS counts,
          jsonb_object_agg(category,ids) FILTER(WHERE ids IS NOT NULL) AS competitors,
          md5(string_agg(category||':'||fingerprint,'|' ORDER BY category)) AS revision
        FROM buckets GROUP BY geo_code
      )
      SELECT w.geo_code AS ward,w.name,w.population::int AS population,s.counts,s.competitors,s.revision,
        round((ST_Area(w.geom::geography)/1e6)::numeric,3)::float8 area_km2
      FROM w LEFT JOIN summary s USING(geo_code) ORDER BY w.geo_code""",
        (category,),
    )


def estimate(study: Study, rows: list[dict[str, Any]]) -> dict[str, Any]:
    orders = {t.ward: t.orders for t in study.transactions}
    if not rows or not any(r.get("osm_pois", r["counts"]) for r in rows):
        raise HTTPException(503, "Chưa nạp đủ địa giới và POI Hà Nội.")
    if set(orders) - {r["ward"] for r in rows}:
        raise HTTPException(422, "Mã xã/phường giao dịch không thuộc bộ dữ liệu.")
    for row in rows:
        counts = row.pop("counts") or {}
        ids = (row.pop("competitors") or {}).get(study.category, [])
        n = counts.get(study.category, 0)
        pop = row["population"]
        pois = row.pop("osm_pois", sum(counts.values()))
        signals = segments(study.category, counts if pois else {})
        # Không ghi nhận điểm nào thường do nguồn thiếu, nên không coi là thị trường trống
        row.update(
            competitors=n or None,
            competitor_ids=ids,
            per_10k=round(10000 * n / pop, 2) if pop and pois and n else None,
            per_km2=round(n / row["area_km2"], 2) if row["area_km2"] and pois and n else None,
            segments=signals,
            signals=sum(signals.values()),
            pois=pois,
            orders=orders.get(row["ward"]),
        )
    peak_pop = max(r["population"] or 0 for r in rows) or 1
    peak_signal = max(r["signals"] for r in rows) or 1
    eligible = [r["orders"] for r in rows if r["orders"] is not None and r["population"] and r["pois"]]
    peak_orders = max(eligible) if len(eligible) > 1 else 0
    for r in rows:
        pop = r["population"]
        base = 60 * pop / peak_pop + 40 * r["signals"] / peak_signal if pop and r["pois"] else None
        r["demand"] = round(base, 1) if base is not None else None
        r["sensitivity"] = (
            {
                "population_40": round(40 * pop / peak_pop + 60 * r["signals"] / peak_signal, 1),
                "population_80": round(80 * pop / peak_pop + 20 * r["signals"] / peak_signal, 1),
            }
            if base is not None
            else None
        )
        r["with_orders"] = (
            round(0.7 * base + 30 * r["orders"] / peak_orders, 1)
            if base is not None and r["orders"] is not None and peak_orders > 0
            else None
        )
    return {
        "wards": rows,
        "category": study.category,
        "period": study.period,
        "coverage": len(orders),
        "validation": order_validation(rows),
        "comparable": peak_orders > 0,
        "complete": len(rows) == 126 and all(r["population"] for r in rows),
        "method": "Chỉ số tương đối 60% dân số và 40% POI bổ trợ, chuẩn hóa theo cực đại từng biến. Nếu có đơn, cột riêng kết hợp 70% chỉ số và 30% số đơn cùng tháng trong mẫu. Không phải doanh số hay khảo sát.",
        "prices": prices(study.price) if study.category == "cafe" else None,
    }


def dashboard(study: Study) -> dict[str, Any]:
    if study.supply != "osm" and study.category != "cafe":
        raise HTTPException(422, "Nguồn hợp nhất chỉ dùng cho cà phê.")
    rows = observations(study.category)
    replace_supply(rows, study.supply)
    result = estimate(study, rows)
    insights(rows)
    result.update(supply=study.supply, supply_label=LABEL[study.supply])
    return result
