"""Unit test cho app.services.customer_insights (dữ liệu hoàn toàn TỔNG HỢP, không phải phiếu thật)."""

import csv
import io
import json

import pytest

from app.services.customer_insights import summarize


def make_row(
    response_id: str = "SYN-001",
    *,
    consent: str = "yes",
    age: str = "22",
    segment: str = "student",
    cluster: str = "xuan_thuy_dai_hoc",
    frequency_per_week: str = "4",
    peak_time_slot: str = "morning;afternoon",
    usual_price_vnd: str = "25000",
    max_price_vnd: str = "35000",
    wait_time_min: str = "5",
    unmet_needs: str = "long_wait;no_parking",
    wants: str = "fast_service;combo_discount",
) -> dict[str, str]:
    return {
        "response_id": response_id,
        "consent": consent,
        "age": age,
        "segment": segment,
        "cluster": cluster,
        "frequency_per_week": frequency_per_week,
        "peak_time_slot": peak_time_slot,
        "usual_price_vnd": usual_price_vnd,
        "max_price_vnd": max_price_vnd,
        "wait_time_min": wait_time_min,
        "unmet_needs": unmet_needs,
        "wants": wants,
    }


def test_empty_input():
    res = summarize([])
    assert res["sample"] == {
        "total_rows": 0,
        "valid_rows": 0,
        "excluded_rows": 0,
        "excluded_reasons": {"duplicate": 0, "missing_consent": 0, "invalid_age": 0},
    }
    assert res["age_range"] == {"min": 18, "max": 35}
    assert res["overall"]["valid_rows"] == 0
    assert res["overall"]["price_vnd"]["usual"] == {"n": 0, "median": None, "min": None, "max": None}
    assert res["overall"]["frequency"]["mean_per_week"] is None
    assert res["overall"]["wait_time_min"]["within_5_min_rate"] is None
    assert res["by_cluster"] == {}
    assert res["by_segment"] == {}


def test_filters_duplicates_missing_consent_and_invalid_age():
    rows = [
        # Hợp lệ: biên dưới 18 và biên trên 35
        make_row("SYN-001", consent="Đồng ý", age="18"),
        make_row("SYN-002", consent="co", age="35"),
        # Trùng theo response_id (không phân biệt hoa/thường và khoảng trắng)
        make_row("  syn-001  ", age="22"),
        # Hai dòng không có response_id giống hệt nhau -> dòng sau bị loại trùng
        make_row("", age="25", segment="office_worker", cluster="duy_tan_van_phong"),
        make_row("", age="25", segment="office_worker", cluster="duy_tan_van_phong"),
        # Thiếu hoặc từ chối đồng ý
        make_row("SYN-003", consent="", age="24"),
        make_row("SYN-004", consent="no", age="24"),
        make_row("SYN-005", consent="0", age="24"),
        # Sai độ tuổi
        make_row("SYN-006", age="17"),
        make_row("SYN-007", age="36"),
        make_row("SYN-008", age="-5"),
        make_row("SYN-009", age="22.5"),
        make_row("SYN-010", age="abc"),
        make_row("SYN-011", age=""),
    ]
    res = summarize(rows)
    sample = res["sample"]
    assert sample["total_rows"] == len(rows)
    assert sample["valid_rows"] == 3
    assert sample["excluded_rows"] == 11
    assert sample["valid_rows"] + sample["excluded_rows"] == sample["total_rows"]
    assert sum(sample["excluded_reasons"].values()) == sample["excluded_rows"]
    assert sample["excluded_reasons"] == {
        "duplicate": 2,
        "missing_consent": 3,
        "invalid_age": 6,
    }


def test_metrics_per_question_sample_sizes_and_clusters():
    rows = [
        # Cụm Xuân Thủy: 2 sinh viên
        make_row(
            "SYN-A1",
            segment="Sinh viên",
            cluster="Xuân Thủy",
            frequency_per_week="5",
            peak_time_slot="Sáng;Sáng;Chiều",  # trùng 'morning' trong cùng phiếu chỉ đếm 1 lần
            usual_price_vnd="25.000",
            max_price_vnd="35,000",
            wait_time_min="4",
            unmet_needs="chờ lâu;không có chỗ dừng",
            wants="giao nhanh;combo rẻ",
        ),
        make_row(
            "SYN-A2",
            segment="student",
            cluster="xuan_thuy_dai_hoc",
            frequency_per_week="3",
            peak_time_slot="morning",
            usual_price_vnd="30000",
            max_price_vnd="",  # bỏ trống câu max_price_vnd
            wait_time_min="-2",  # không hợp lệ -> chỉ loại khỏi câu wait_time_min
            unmet_needs="long_wait",
            wants="fast_service;mo_cua_som",
        ),
        # Cụm Duy Tân: 2 người đi làm
        make_row(
            "SYN-B1",
            segment="Nhân viên văn phòng",
            cluster="Duy Tân",
            frequency_per_week="1",
            peak_time_slot="morning;noon",
            usual_price_vnd="40000",
            max_price_vnd="55000",
            wait_time_min="10",
            unmet_needs="giá cao",
            wants="đặt trước online",
        ),
        make_row(
            "SYN-B2",
            segment="office_worker",
            cluster="duy_tan_van_phong",
            frequency_per_week="0",
            peak_time_slot="afternoon",
            usual_price_vnd="2000000",  # > 1.000.000 VND -> loại khỏi câu usual_price_vnd
            max_price_vnd="45000",
            wait_time_min="5",
            unmet_needs="",
            wants="chat_luong_on_dinh",
        ),
    ]

    res = summarize(rows)
    assert res["sample"]["valid_rows"] == 4

    overall = res["overall"]
    assert overall["question_sample_sizes"] == {
        "segment": 4,
        "cluster": 4,
        "frequency_per_week": 4,
        "peak_time_slot": 4,
        "usual_price_vnd": 3,
        "max_price_vnd": 3,
        "wait_time_min": 3,
        "unmet_needs": 3,
        "wants": 4,
    }
    assert overall["frequency"] == {
        "n": 4,
        "mean_per_week": 2.25,
        "median_per_week": 2.0,
        "frequent_buyers_count": 2,
        "frequent_buyers_rate": 0.5,
        "distribution": {"0": 1, "1_2": 1, "3_4": 1, "5_plus": 1},
    }
    assert overall["price_vnd"]["usual"] == {"n": 3, "median": 30000.0, "min": 25000.0, "max": 40000.0}
    assert overall["price_vnd"]["max_willing"] == {"n": 3, "median": 45000.0, "min": 35000.0, "max": 55000.0}
    assert overall["wait_time_min"] == {
        "n": 3,
        "mean": pytest.approx(6.33, abs=0.01),
        "median": 5.0,
        "max": 10.0,
        "within_5_min_rate": pytest.approx(2 / 3, abs=1e-4),
    }

    assert set(res["by_cluster"]) == {"xuan_thuy_dai_hoc", "duy_tan_van_phong"}
    xt = res["by_cluster"]["xuan_thuy_dai_hoc"]
    assert xt["valid_rows"] == 2
    assert xt["peak_time_slots"]["items"][0] == {"code": "morning", "count": 2, "rate": 1.0}
    assert xt["unmet_needs"]["items"][0] == {"code": "long_wait", "count": 2, "rate": 1.0}
    assert xt["by_segment"]["student"]["wants"]["items"][0] == {
        "code": "fast_service",
        "count": 2,
        "rate": 1.0,
    }

    assert list(res["by_segment"]) == ["student", "office_worker"]
    assert res["by_segment"]["student"]["share"] == 0.5
    assert res["by_segment"]["office_worker"]["unmet_needs"]["items"] == [
        {"code": "high_price", "count": 1, "rate": 1.0}
    ]


def test_never_returns_pii_or_response_ids():
    pii_values = [
        "SYN-SECRET-999",
        "Nguyen Van A",
        "khachhang@example.com",
        "0912345678",
        "0912-345-678",
        "So 12 Duong Cau Giay",
        "001203004567",
        "secret_segment_text",
    ]
    row = make_row(
        "SYN-SECRET-999",
        segment="secret_segment_text",
        cluster="0912-345-678",
        unmet_needs="khachhang@example.com;long_wait;0912345678",
        wants="fast_service;001203004567",
    )
    row.update(
        {
            "full_name": "Nguyen Van A",
            "ho_ten": "Nguyen Van A",
            "email": "khachhang@example.com",
            "phone": "0912345678",
            "so_dien_thoai": "0912-345-678",
            "address": "So 12 Duong Cau Giay",
            "cccd": "001203004567",
        }
    )

    res = summarize([row])
    serialized = json.dumps(res, ensure_ascii=False)
    for secret in pii_values:
        assert secret not in serialized

    assert res["overall"]["question_sample_sizes"]["cluster"] == 0
    assert list(res["by_segment"]) == ["other"]
    assert res["overall"]["unmet_needs"]["items"] == [{"code": "long_wait", "count": 1, "rate": 1.0}]
    assert res["overall"]["wants"]["items"] == [{"code": "fast_service", "count": 1, "rate": 1.0}]


def test_csv_dict_reader_with_bom_and_missing_columns():
    csv_text = (
        "\ufeffresponse_id,consent,age,segment,cluster,frequency_per_week,usual_price_vnd\n"
        "SYN-CSV-1,yes,21,student,cau_giay,2,25000\n"
        "SYN-CSV-2,yes,28,office_worker,trung_kinh,4\n"
    )
    reader = csv.DictReader(io.StringIO(csv_text))
    res = summarize(list(reader))
    assert res["sample"]["valid_rows"] == 2
    assert set(res["by_cluster"]) == {"cau_giay_trung_tam", "trung_kinh_yen_hoa"}
    assert res["overall"]["question_sample_sizes"]["usual_price_vnd"] == 1
    assert res["overall"]["price_vnd"]["usual"]["median"] == 25000.0
