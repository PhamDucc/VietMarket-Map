"""Additional views are separate from the twelve source layers and analytical data."""

from pipelines.load.common import DATA_DIR

COVERAGE_INDEX = DATA_DIR / "processed/company_coverage.sqlite"
VIEWS = {
    "coverage": "Danh bạ và điểm tham khảo mới",
    "additional": "Doanh nghiệp mới có mốc",
    "proximity": "Mốc đoạn đường, thôn và nội suy",
    "consensus": "Mốc đối chiếu OSM và Overture",
    "refinement": "Đề xuất thay mốc cũ",
}
