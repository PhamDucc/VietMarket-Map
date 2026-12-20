"""Screen wards on observed infrastructure, without elicited preferences."""

from typing import Any

from app.db.session import query_one
from app.services.screening import ScreenIn, load_wards, screen


def scenario(rows: list[dict[str, Any]], study: str | None, codes: list[str] | None = None) -> dict[str, Any]:
    def run(weight: float) -> dict[str, Any]:
        return screen(
            rows, ScreenIn(study=study, codes=codes, weights={"business": 0, "competition": weight})
        )

    result = run(15)
    for weight in (5, 25):
        other = {v["geo_code"]: v["rank"] for v in run(weight)["results"]}
        for item in result["results"]:
            item.setdefault("ranks_by_competition_weight", {})[str(weight)] = other[item["geo_code"]]
    result.update(
        method="secondary",
        survey_used=False,
        note="Mật độ dân cư tham chiếu 2025 và dữ liệu OSM. Thiếu quan sát được để trống. Không suy ra doanh thu, sở thích hay số khách từ mật độ.",
        units={"residents": "người/km²", "access": "km/km²", "anchors": "POI/km²", "competition": "POI/km²"},
        hypotheses=[
            {
                "segment": "Người học và người đi lại",
                "signal": "anchors",
                "test": "So sánh số trường, chợ và trạm với nguồn cung đồ uống trong 400 m. Thử giả thuyết cần phục vụ nhanh.",
            },
            {
                "segment": "Cư dân",
                "signal": "residents",
                "test": "Đối chiếu mật độ dân số và đường tiếp cận với giá niêm yết và giờ mở cửa công khai.",
            },
        ],
    )
    return result


def secondary(codes: list[str] | None = None) -> dict[str, Any]:
    record = query_one("""SELECT study FROM market_measurements WHERE source='OSM-Hanoi-proxy-v1'
       AND study LIKE 'secondary-%' ORDER BY collected_on DESC LIMIT 1""")
    study = record["study"] if record else None
    return scenario(load_wards(study), study, codes)
