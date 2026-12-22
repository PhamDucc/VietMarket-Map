"""Tổng hợp bằng chứng nhu cầu gián tiếp từ kết quả `segments(ward)` (thuần Python, offline).

Tách bạch hoàn toàn giữa quan sát không gian (số POI `osm_pois` theo bốn nhóm
trường học, văn phòng, giao thông, chợ) và giả thuyết nhu cầu / lựa chọn sản phẩm.
Không suy ra số khách, lượt mua, doanh thu hay sức mua từ mật độ POI.
"""

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

SEGMENT_KEYS: tuple[str, ...] = ("education", "office", "transit", "market")

SEGMENT_SPECS: dict[str, dict[str, Any]] = {
    "education": {
        "label": "Trường học (giả thuyết người học)",
        "segment_hypothesis": "Có thể có học sinh, sinh viên hoặc phụ huynh qua lại theo khung giờ học.",
        "need_hypothesis": "Nhu cầu giả định hướng tới đồ uống vừa ngân sách, dễ uống và có chỗ ngồi học/chờ.",
        "product_options": [
            "Cà phê sữa/trà trái cây cỡ tiêu chuẩn ở mức giá phổ thông để thử nghiệm",
            "Combo đồ uống và bánh nhẹ trong khung giờ sáng hoặc tan học",
            "Lựa chọn ít caffeine hoặc không caffeine cho nhóm học sinh",
        ],
        "secondary_checks": [
            "Đối chiếu cấp học, quy mô đào tạo công bố và giờ vào/tan học trên cổng thông tin trường",
            "So sánh giá niêm yết theo cùng dung tích, Wi-Fi và chỗ ngồi của các quán quanh khu vực trên menu công khai",
            "Kiểm tra bán kính đi bộ thực tế từ cổng trường đến các điểm bán hiện hữu trên bản đồ OSM",
        ],
    },
    "office": {
        "label": "Văn phòng (giả thuyết người làm văn phòng)",
        "segment_hypothesis": "Có thể có nhân sự làm việc theo giờ hành chính xung quanh các tòa nhà/cơ quan.",
        "need_hypothesis": "Nhu cầu giả định nhấn mạnh tốc độ phục vụ nhanh buổi sáng, độ ổn định vị và tiện mang lên văn phòng.",
        "product_options": [
            "Cà phê phin/espresso pha nhanh phục vụ giờ cao điểm sáng và đầu giờ chiều",
            "Dòng đóng chai hoặc cỡ lớn phù hợp đặt theo nhóm văn phòng",
            "Gói đặt trước/mang đi giảm thời gian chờ tại quầy",
        ],
        "secondary_checks": [
            "Đối chiếu danh bạ doanh nghiệp và phân bố tòa nhà văn phòng theo cùng mã xã/phường VN-2025",
            "Xem giờ mở cửa công khai và thông tin dịch vụ mang đi/đặt trước của các chuỗi đối chiếu",
            "So sánh mức giá niêm yết nhóm cà phê truyền thống và đặc biệt qua dữ liệu menu tham khảo",
        ],
    },
    "transit": {
        "label": "Giao thông (giả thuyết người đi lại)",
        "segment_hypothesis": "Có thể có dòng người trung chuyển tại bến xe, nhà ga hoặc trạm dừng công cộng.",
        "need_hypothesis": "Nhu cầu giả định ưu tiên mua nhanh mang đi, dễ cầm và thuận đường tiếp cận điểm đón.",
        "product_options": [
            "Đồ uống mang đi đóng nắp chắc chắn, thời gian pha ngắn",
            "Cà phê đá, nước giải khát cơ bản dễ phục vụ liên tục",
            "Tùy chọn thanh toán không tiền mặt để rút ngắn lượt giao dịch",
        ],
        "secondary_checks": [
            "Đối chiếu lộ trình tuyến xe buýt/đường sắt đô thị và tần suất công bố của đơn vị vận tải",
            "Kiểm tra lối đi bộ tiếp cận, vỉa hè và chiều đường một chiều qua mạng đường OSM",
            "Đối chiếu giờ mở cửa sớm/muộn và vị trí điểm dừng gần nhất trên dữ liệu bản đồ công khai",
        ],
    },
    "market": {
        "label": "Chợ (giả thuyết người mua sắm)",
        "segment_hypothesis": "Có thể có tiểu thương hoặc người dân ghé khu vực chợ theo khung giờ họp chợ.",
        "need_hypothesis": "Nhu cầu giả định thiên về điểm dừng giải khát gần lối ra vào chợ, giá dễ tiếp cận và phục vụ nhanh.",
        "product_options": [
            "Cà phê truyền thống và trà đá/trà trái cây giá dễ tiếp cận",
            "Khẩu phần gọn, pha nhanh phù hợp ghé ngắn trước hoặc sau khi mua sắm",
            "Điều chỉnh giờ mở cửa thử nghiệm khớp khung giờ hoạt động của chợ",
        ],
        "secondary_checks": [
            "Đối chiếu thông tin chợ, loại hình và khung giờ hoạt động từ nguồn hành chính/công khai",
            "Kiểm tra vị trí cổng chợ, khoảng cách đi bộ và khả năng dừng xe trên dữ liệu đường OSM",
            "So sánh mặt bằng giá niêm yết công khai của các đồ uống cơ bản tại quán lân cận",
        ],
    },
}

BASE_LIMITATIONS: tuple[str, ...] = (
    "Số POI điểm neo chỉ là tín hiệu không gian gián tiếp từ osm_pois; không phải số khách, lưu lượng hay lượt mua.",
    "Không suy ra sức mua, mức sẵn lòng trả, doanh thu hoặc khoảng trống nhu cầu thực từ số lượng POI.",
    "Bốn nhóm trường học, văn phòng, giao thông và chợ có thể chồng lấp cùng một đối tượng ở các khung giờ khác nhau.",
    "Giá trị 0 trong dữ liệu mở OSM có thể do chưa được gắn nhãn/thu thập đầy đủ, không đồng nghĩa ngoài thực tế không có.",
    "Phân tích này hoàn toàn từ dữ liệu thứ cấp ngoại tuyến, chưa sử dụng phiếu khảo sát, WeMap hay dữ liệu giao dịch.",
)

NOTE = (
    "Kết quả tách riêng quan sát (số điểm neo osm_pois và dân số tham chiếu hn_plan 2025) "
    "và giả thuyết gợi ý. Không khẳng định số khách, lượt mua hay sức mua thực tế tại địa bàn."
)


def _positive_finite(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if not isinstance(value, int | float):
        return None
    num = float(value)
    return num if math.isfinite(num) and num > 0 else None


def _non_negative_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Trường '{field}' phải là số nguyên không âm.")
    return value


def _normalize_segments(raw_segments: Any) -> dict[str, int]:
    if raw_segments is None:
        return dict.fromkeys(SEGMENT_KEYS, 0)
    if isinstance(raw_segments, str | bytes) or not isinstance(raw_segments, Sequence):
        raise ValueError("Trường 'segments' phải là danh sách.")
    counts = dict.fromkeys(SEGMENT_KEYS, 0)
    for item in raw_segments:
        if not isinstance(item, Mapping):
            raise ValueError("Mỗi phần tử trong 'segments' phải là object.")
        seg = item.get("segment")
        if seg in counts:
            counts[seg] = _non_negative_int(item.get("anchors", 0), f"segments.{seg}.anchors")
    return counts


def demand_evidence(base: dict[str, Any]) -> dict[str, Any]:
    """Chuyển kết quả `segments(ward)` thành đánh giá bằng chứng nhu cầu gián tiếp (hàm thuần)."""
    if not isinstance(base, Mapping):
        raise ValueError("Đầu vào 'base' phải là dict kết quả từ segments(ward).")

    ward = base.get("ward")
    name = base.get("name")
    population = _positive_finite(base.get("population"))
    observed_pois = _non_negative_int(base.get("observed_pois", 0), "observed_pois")
    observed_cafes = _non_negative_int(base.get("observed_cafes", 0), "observed_cafes")
    anchor_counts = _normalize_segments(base.get("segments"))

    raw_sources = base.get("sources")
    if isinstance(raw_sources, Sequence) and not isinstance(raw_sources, str | bytes) and raw_sources:
        sources = [str(s) for s in raw_sources]
    else:
        sources = ["osm_pois", "hn_plan 2025"]

    total_anchors = sum(anchor_counts.values())
    missing_pois = observed_pois == 0 and total_anchors == 0
    missing_pop = population is None

    signals: list[dict[str, Any]] = []
    for key in SEGMENT_KEYS:
        anchors = anchor_counts[key]
        per_10k = (
            round(anchors * 10000.0 / population, 2)
            if (population is not None and not missing_pois)
            else None
        )
        share = round(anchors / total_anchors, 4) if total_anchors > 0 else None
        signals.append(
            {
                "segment": key,
                "label": SEGMENT_SPECS[key]["label"],
                "anchors": anchors,
                "per_10k_residents": per_10k,
                "share_of_anchors": share,
                "evidence": "observed" if anchors > 0 else "not_observed",
                "rank": None,
                "tied": False,
                "signal_level": "not_observed",
            }
        )

    signals.sort(key=lambda s: (s["anchors"] == 0, -s["anchors"], SEGMENT_KEYS.index(s["segment"])))

    prev_anchors: int | None = None
    prev_rank = 0
    for idx, sig in enumerate(signals, start=1):
        if sig["anchors"] == 0:
            sig["rank"] = None
            continue
        if prev_anchors is not None and sig["anchors"] == prev_anchors:
            sig["rank"] = prev_rank
        else:
            sig["rank"] = idx
            prev_rank = idx
            prev_anchors = sig["anchors"]

    rank_counts = Counter(sig["rank"] for sig in signals if sig["rank"] is not None)
    leading_segments = [sig["segment"] for sig in signals if sig["rank"] == 1]
    has_tie = any(cnt > 1 for cnt in rank_counts.values())
    has_top_tie = len(leading_segments) > 1

    for sig in signals:
        rank = sig["rank"]
        if rank is None:
            sig["tied"] = False
            sig["signal_level"] = "not_observed"
        else:
            sig["tied"] = rank_counts[rank] > 1
            if rank == 1:
                sig["signal_level"] = "tied_leading" if has_top_tie else "leading"
            else:
                sig["signal_level"] = "secondary"

    ranking_basis: str | None
    if total_anchors == 0:
        status = "insufficient_signals"
        ranking_basis = None
    elif missing_pop:
        status = "partial_no_population"
        ranking_basis = "anchors"
    else:
        status = "sufficient"
        ranking_basis = "per_10k_residents"

    hypotheses: list[dict[str, Any]] = []
    for sig in signals:
        if sig["anchors"] == 0:
            continue
        spec = SEGMENT_SPECS[sig["segment"]]
        hypotheses.append(
            {
                "segment": sig["segment"],
                "label": spec["label"],
                "rank": sig["rank"],
                "tied": sig["tied"],
                "signal_level": sig["signal_level"],
                "observed_anchors": sig["anchors"],
                "observed_per_10k_residents": sig["per_10k_residents"],
                "segment_hypothesis": spec["segment_hypothesis"],
                "need_hypothesis": spec["need_hypothesis"],
                "product_options": list(spec["product_options"]),
                "secondary_checks": list(spec["secondary_checks"]),
                "measured_customers": None,
                "measured_purchase_rate": None,
                "measured_purchasing_power": None,
            }
        )

    missing_data: list[str] = []
    if missing_pois:
        missing_data.append(
            "Chưa ghi nhận POI osm_pois nào nằm trọn trong xã, phường này; chưa đủ tín hiệu để so sánh."
        )
    elif total_anchors == 0:
        missing_data.append(
            "Không ghi nhận điểm neo nào thuộc 4 nhóm (trường học, văn phòng, giao thông, chợ) trong osm_pois."
        )
    if missing_pop:
        missing_data.append(
            "Thiếu dân số tham chiếu hn_plan 2025 hợp lệ; chỉ xếp hạng tương đối theo số điểm neo, không tính tỷ lệ trên 10.000 dân."
        )
    unobserved_labels = [SEGMENT_SPECS[s["segment"]]["label"] for s in signals if s["anchors"] == 0]
    if unobserved_labels and not missing_pois and total_anchors > 0:
        missing_data.append(
            f"Chưa ghi nhận tín hiệu OSM cho nhóm: {', '.join(unobserved_labels)} (có thể do thiếu dữ liệu mở)."
        )
    if not missing_pois and observed_cafes == 0:
        missing_data.append(
            "Chưa ghi nhận POI quán cà phê (cafe) trong osm_pois; không đồng nghĩa địa bàn thiếu đối thủ cạnh tranh."
        )

    limitations = list(BASE_LIMITATIONS)
    if has_top_tie:
        limitations.append(
            "Có nhiều nhóm tín hiệu đồng hạng dẫn đầu; cần đối chiếu thêm nguồn thứ cấp trước khi ưu tiên một giả thuyết."
        )

    return {
        "ward": ward,
        "name": name,
        "status": status,
        "survey_used": False,
        "measured_demand": None,
        "measured_purchasing_power": None,
        "observations": {
            "ward": ward,
            "name": name,
            "population": population,
            "observed_pois": observed_pois,
            "observed_cafes": observed_cafes,
            "total_anchors": total_anchors,
            "observed_segment_count": sum(1 for sig in signals if sig["anchors"] > 0),
            "ranking_basis": ranking_basis,
            "leading_segments": leading_segments,
            "has_tie": has_tie,
            "has_top_tie": has_top_tie,
            "signals": signals,
        },
        "hypotheses": hypotheses,
        "missing_data": missing_data,
        "limitations": limitations,
        "note": NOTE,
        "sources": sources,
    }
