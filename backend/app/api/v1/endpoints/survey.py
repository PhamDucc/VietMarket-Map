import csv
from typing import Any

from fastapi import APIRouter, HTTPException

from app.schemas.survey import SurveyCountIn, SurveyCountOut
from app.services import survey as svc
from app.services.customer_insights import ALLOWED_COLUMNS, summarize
from pipelines.load.common import DATA_DIR

router = APIRouter(prefix="/survey", tags=["survey"])


@router.post(
    "/count", response_model=SurveyCountOut, summary="Đếm điểm và dân số ước tính trong vùng khảo sát vẽ tay"
)
def survey_count(body: SurveyCountIn) -> dict[str, Any]:
    return svc.count_in_polygon(body.polygon.model_dump())


SURVEY_CSV = DATA_DIR / "private" / "survey.csv"
MIN_SAMPLE = 5


def _large_groups(groups: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in groups.items() if v["valid_rows"] >= MIN_SAMPLE}


@router.get("/summary", summary="Tổng hợp ẩn danh theo cụm và nhóm khách hàng")
def survey_summary() -> dict[str, Any]:
    rows = []
    try:
        with SURVEY_CSV.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            fields = reader.fieldnames or []
            if not {"response_id", "consent", "age"}.issubset(fields) or len(set(fields)) != len(fields):
                raise ValueError
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError
                rows.append({k: row.get(k, "") for k in ALLOWED_COLUMNS})
    except FileNotFoundError:
        status = "unavailable"
    except (ValueError, csv.Error, OSError) as exc:
        raise HTTPException(503, "Cần kiểm tra lại tệp khảo sát ẩn danh.") from exc
    else:
        status = "available"
    result = summarize(rows)
    if result["sample"]["valid_rows"] < MIN_SAMPLE:
        return {
            "status": "insufficient_sample" if status == "available" else status,
            "sample": result["sample"],
            "age_range": result["age_range"],
            "overall": None,
            "by_segment": {},
            "by_cluster": {},
        }
    result["by_cluster"] = _large_groups(result["by_cluster"])
    result["by_segment"] = _large_groups(result["by_segment"])
    for cluster in result["by_cluster"].values():
        cluster["by_segment"] = _large_groups(cluster["by_segment"])
    return {"status": status, **result}
