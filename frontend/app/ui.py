"""Hằng số giao diện và bộ lọc Jinja2 (định dạng số kiểu Việt Nam, nhãn trạng thái dữ liệu)."""

from pathlib import Path
from typing import Any

from starlette.requests import Request

STATIC_DIR = Path(__file__).parent / "static"

INDICATORS: list[dict[str, str]] = [
    {
        "id": "population",
        "label": "Dân số",
        "unit": "người",
        "note": "Số tuyệt đối; chỉ hiện khi đã nạp dữ liệu dân số.",
        "digits": "0",
    },
    {
        "id": "cafe_density",
        "label": "Mật độ quán cà phê",
        "unit": "quán/km²",
        "note": "Tỷ lệ theo diện tích; từ dữ liệu mở OSM, có thể thiếu quán. Nơi OSM chưa ghi quán nào để màu xám.",
        "digits": "1",
    },
    {
        "id": "anchor_density",
        "label": "Mật độ trường, văn phòng, giao thông",
        "unit": "điểm/km²",
        "note": "Tỷ lệ theo diện tích; chỉ báo tiếp cận.",
        "digits": "1",
    },
    {
        "id": "n_cafe",
        "label": "Số quán cà phê",
        "unit": "quán",
        "note": "Số tuyệt đối; phường lớn sẽ có số cao hơn. Nơi OSM chưa ghi quán nào để màu xám.",
        "digits": "0",
    },
    {
        "id": "cafe_gap",
        "label": "Khoảng trống quán cà phê",
        "unit": "quán",
        "note": "Số quán còn thiếu để bằng mức chung Hà Nội theo dân số; 0 là đã bằng hoặc nhiều hơn. "
        "Không phải nhu cầu thật. Nơi OSM chưa ghi quán nào để màu xám vì có thể thiếu dữ liệu.",
        "digits": "1",
    },
]
DEFAULT_INDICATOR = "cafe_density"

CATS: list[dict[str, str]] = [
    {"id": "cafe", "label": "Quán cà phê (đối thủ)", "color": "#B4532A"},
    {"id": "education", "label": "Trường học", "color": "#2F6DA3"},
    {"id": "office", "label": "Văn phòng", "color": "#4F7A3A"},
    {"id": "transit", "label": "Bến xe, trạm", "color": "#7A5EA8"},
    {"id": "health", "label": "Y tế", "color": "#A83C60"},
    {"id": "finance", "label": "Tài chính", "color": "#255353"},
    {"id": "food", "label": "Ăn uống", "color": "#D47717"},
    {"id": "retail", "label": "Bán lẻ", "color": "#167F95"},
    {"id": "market", "label": "Chợ", "color": "#8F581A"},
]
# Ngành có thể mở cửa hàng; trạm xe, trường, chợ, văn phòng chỉ là điểm hút khách
SITE_CATS: list[dict[str, str]] = [
    {"id": "cafe", "label": "Cà phê"},
    {"id": "food", "label": "Ăn uống"},
    {"id": "retail", "label": "Bán lẻ"},
    {"id": "finance", "label": "Tài chính"},
    {"id": "health", "label": "Y tế"},
]
CAT_LABELS = {c["id"]: c["label"] for c in CATS}

_STATUS = {
    "observed": ("Quan sát", "ok"),
    "modeled": ("Ước tính", "warn"),
    "survey": ("Khảo sát", "ok"),
    "demo": ("Demo", "bad"),
    "reference": ("Tham chiếu", "warn"),
}


# Đổi phiên bản thì tính lại hai mã SRI
WEMAP_SDK = "wemap-gl-js@0.0.4"
WEMAP_SRI = {
    "css": "sha384-W1ML+uebA2Rvudvq50HfdGyCybJ2qpSachcdPYlkBu2wnAkxG3wy4b30LTFAA4br",
    "js": "sha384-36gC+xGQrJdTFRRU3SLPe6TriOu0JcKt1jbk67c8bS88FuMF5T4BdMLccbkHro7N",
}


def wemap_sdk(offline: bool) -> dict[str, dict[str, str]]:
    """Địa chỉ và mã SRI của WeMap GL JS: bản chép trong máy hoặc unpkg."""
    base = f"/static/vendor/{WEMAP_SDK}" if offline else f"https://unpkg.com/{WEMAP_SDK}/dist"
    return {kind: {"url": f"{base}/wemap-gl.{kind}", "integrity": sri} for kind, sri in WEMAP_SRI.items()}


def asset(path: str) -> str:
    """Đường dẫn tệp tĩnh kèm thời điểm sửa, để trình duyệt không dùng lại CSS và JS cũ."""
    return f"/static/{path}?v={(STATIC_DIR / path).stat().st_mtime_ns // 1_000_000_000}"


def origin(request: Request) -> str:
    """Địa chỉ gốc của trang. Ảnh chia sẻ cần đường dẫn đầy đủ; sau proxy thì giao thức nằm trong header."""
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip()
    return f"{'https' if 'https' in (proto, request.url.scheme) else 'http'}://{request.url.netloc}"


PERIOD = ("poi_from", "poi_to")


def poi_period(meta: dict[str, Any] | None) -> str:
    """Ngày chụp dữ liệu điểm quan tâm; chuỗi rỗng khi nguồn không ghi ngày."""
    days = {"/".join(reversed(d.split("-"))): None for d in ((meta or {}).get(k) for k in PERIOD) if d}
    return " – ".join(days)


def fmt(v: Any, digits: int = 0) -> str:
    """1234567.8 -> '1.234.568' (digits=0) hoặc '1.234.567,8' (digits=1); None -> 'chưa có'."""
    if v is None:
        return "chưa có"
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    if x != x:  # NaN
        return "chưa có"
    s = f"{x:,.{digits}f}"
    if digits:
        s = s.rstrip("0").rstrip(".")
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def status_label(s: str | None) -> dict[str, str] | None:
    if not s:
        return None
    text, tone = _STATUS.get(s, (s, "warn"))
    return {"text": text, "tone": tone}


def confidence_tone(label: str) -> str:
    return {"cao": "ok", "thấp": "bad"}.get(label, "warn")


# Phường thí điểm: hồ sơ có thêm phần khách hàng cần gì, muốn gì
PILOT_WARD = "00166"

# Lựa chọn ở bước Chọn; "anchor" là tên loại điểm dùng để đếm cho nhóm đó
START_GROUPS: list[dict[str, str]] = [
    {"id": "office", "label": "Người làm văn phòng", "anchor": "điểm văn phòng"},
    {"id": "education", "label": "Người học", "anchor": "trường học"},
    {"id": "transit", "label": "Người đi lại", "anchor": "bến xe, trạm"},
]
START_BUDGETS = [25000, 30000, 35000, 40000, 50000, 100000]
DEFAULT_BUDGET = 35000

# Ngày của bản chính sách đang hiện. Lưu kèm tài khoản lúc đăng ký để biết người dùng đã đồng ý với bản nào
POLICY_VERSION = "2026-12-29"
ISSUES_URL = "https://github.com/PhamDucc/VietMarket-Map/issues"
