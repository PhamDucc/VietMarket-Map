"""Share the same study, eligibility and comparison set as the secondary JSON route."""

import csv
from io import StringIO
from typing import Any


def cell(value: object) -> object:
    # Treat spreadsheet formulas as text, including values preceded by whitespace.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def to_csv(report: dict[str, Any], codes: list[str] | None) -> bytes:
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    metrics = report["active"]
    writer.writerow(
        [
            "ma_xa",
            "ten",
            "dien_tich_km2",
            "dan_so",
            "nam_dan_so",
            "nguon_dan_so",
            "phien_ban",
            "dot",
            "loc_ma_xa",
            "so_dia_ban_du_dieu_kien",
            "du_dieu_kien",
            "thieu_chi_tieu",
            "diem",
            "hang",
            "hang_canh_tranh_5",
            "hang_canh_tranh_25",
            "nhan_dinh",
            *[
                f"{k}_{label}"
                for k in metrics
                for label in ("mat_do", "don_vi", "trong_so", "dong_gop", "nguon", "ky")
            ],
            "cong_thuc",
            "ghi_chu",
        ]
    )
    formula = "Min-max trên tập đủ dữ liệu. Giá trị đồng nhất nhận 0,5. Đảo chiều cạnh tranh. Điểm = 100 × tổng giá trị chuẩn hóa có trọng số / tổng trọng số."
    for r in report["results"]:
        fields = [
            r["geo_code"],
            r["name"],
            r["area_km2"],
            r["residents"],
            report["period"],
            report["population_source"],
            report["geography_version"],
            report["study"],
            "|".join(codes or []) or "all",
            report["eligible_count"],
            "co" if r["eligible"] else "khong",
            "|".join(r["missing"]),
            r["score"],
            r["rank"],
            r["ranks_by_competition_weight"]["5"],
            r["ranks_by_competition_weight"]["25"],
            r["recommendation"],
        ]
        for k in metrics:
            measure = r["measures"].get(k, {})
            source, period = (
                (report["population_source"], report["period"])
                if k == "residents"
                else (measure.get("source"), measure.get("collected_on"))
            )
            fields.extend(
                [
                    r["density"][k],
                    report["units"][k],
                    report["weights"][k],
                    r["contributions"].get(k),
                    source,
                    period,
                ]
            )
        writer.writerow(map(cell, [*fields, formula, report["note"]]))
    return stream.getvalue().encode("utf-8-sig")
