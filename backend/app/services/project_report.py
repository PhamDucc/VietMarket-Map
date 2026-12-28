"""Báo cáo PDF của một dự án đã lưu.

Dự án chỉ giữ lựa chọn, nên mọi con số ở đây được tính lại trên dữ liệu hiện có lúc tải, bằng đúng các dịch vụ
mà giao diện đang dùng. Phần nào thiếu dữ liệu thì ghi rõ trong báo cáo, các phần khác vẫn có.
"""

import json
import math
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from html import escape
from io import BytesIO
from typing import Any

from fastapi import HTTPException
from PIL import Image
from pydantic import TypeAdapter
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table

from app.db.session import Row
from app.repositories import pois as pois_repo
from app.repositories import project_report as repo
from app.repositories import site_checks as around_repo
from app.schemas.project import Content, GridPlan, MapPlan, SitesPlan
from app.services import regions
from app.services.coffee_cache import grid_snapshot
from app.services.ranking import rank
from app.services.site_checks import checklist
from app.services.start import menu, persona
from app.services.studio import compare
from app.services.studio_reports import font
from app.services.survey import count_in_polygon
from pipelines.coffee_score import with_parts

VIETNAM = timezone(timedelta(hours=7))
MARGIN = 42
WIDTH = A4[0] - 2 * MARGIN
MAP_HEIGHT = 245
MAX_IMAGE = 4_000_000  # Vercel chặn yêu cầu trên 4,5 MB
INK, MUTED, GREEN, LINE, RUST = map(HexColor, ("#1f2a25", "#5b6962", "#11594e", "#d5dcd7", "#b5482f"))
BLUE = HexColor("#2f5fa8")

CATEGORIES = {
    "cafe": "Cà phê",
    "food": "Ăn uống",
    "retail": "Bán lẻ",
    "finance": "Tài chính",
    "health": "Y tế",
    "education": "Trường học",
    "office": "Văn phòng",
    "transit": "Bến xe, trạm",
    "market": "Chợ",
}
STATUS = {"observed": "quan sát", "modeled": "ước tính", "demo": "dữ liệu demo", "reference": "tham chiếu"}
SUPPLY = {"osm": "OpenStreetMap", "merged": "hợp nhất nhiều nguồn", "strict": "hợp nhất, loại mốc nghi trùng"}
CHECKED = {"ok": "Đã kiểm tra, ổn", "issue": "Đã kiểm tra, có vấn đề"}
MISSING = "chưa có dữ liệu"
MAJOR = ("motorway", "trunk", "primary", "secondary")
MINOR = (*MAJOR, "tertiary", "residential", "living_street", "unclassified", "pedestrian")

Point = tuple[float, float]


def num(value: float | None, digits: int = 0) -> str:
    """Số kiểu Việt Nam; thiếu thì nói thiếu, không ghi 0."""
    if value is None:
        return MISSING
    text = f"{value:,.{digits}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return text.rstrip("0").rstrip(",") if digits else text


def at(p: Point) -> str:
    return f"{p[1]:.5f}, {p[0]:.5f}"


def distance(a: Point, b: Point) -> float:
    x1, y1, x2, y2 = map(math.radians, (*a, *b))
    h = math.sin((y2 - y1) / 2) ** 2 + math.cos(y1) * math.cos(y2) * math.sin((x2 - x1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


# ---------- khối chữ và bảng ----------
def style(size: float, color: Any = INK, **kw: Any) -> ParagraphStyle:
    return ParagraphStyle(
        f"s{size}", fontName=font(), fontSize=size, leading=size * 1.45, textColor=color, **kw
    )


def text(value: str, size: float = 9, color: Any = INK, **kw: Any) -> Paragraph:
    # Tên dự án, tên quán do người dùng hoặc dữ liệu mở đặt: không để thành thẻ định dạng
    return Paragraph(escape(value), style(size, color, **kw))


def heading(value: str) -> Paragraph:
    return text(value, 12.5, GREEN, spaceBefore=14, spaceAfter=5, keepWithNext=1)


def note(value: str) -> Paragraph:
    return text(value, 8, MUTED, spaceBefore=3)


def grid(rows: list[list[str]], widths: list[float], header: bool = True) -> Table:
    total = sum(widths)
    body = [
        [
            text(c, 8, white if header and not i else MUTED if not header and not j else INK)
            for j, c in enumerate(row)
        ]
        for i, row in enumerate(rows)
    ]
    look: list[tuple[Any, ...]] = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        look.append(("BACKGROUND", (0, 0), (-1, 0), GREEN))
    return Table(
        body, colWidths=[WIDTH * w / total for w in widths], repeatRows=1 if header else 0, style=look
    )


# ---------- bản đồ ----------
def _lines(geometry: dict[str, Any] | None) -> Iterator[list[Point]]:
    if not geometry or not geometry.get("coordinates"):
        return
    kind, c = geometry["type"], geometry["coordinates"]
    if kind == "LineString":
        yield c
    elif kind in ("MultiLineString", "Polygon"):
        yield from c
    elif kind == "MultiPolygon":
        for part in c:
            yield from part


@dataclass
class Sketch:
    """Nội dung vẽ: ô tô màu, ranh giới, vòng tròn, điểm có nhãn."""

    box: repo.Box
    boundary: dict[str, Any] | None = None
    cells: list[tuple[dict[str, Any], Any, bool]] = field(default_factory=list)
    circles: list[tuple[Point, float]] = field(default_factory=list)
    pins: list[tuple[str, Point]] = field(default_factory=list)


def around(points: list[Point], margin_m: float) -> repo.Box:
    lat = sum(p[1] for p in points) / len(points)
    dy = margin_m / 111320
    dx = dy / math.cos(math.radians(lat))
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs) - dx, min(ys) - dy, max(xs) + dx, max(ys) + dy


def mercator(lat: float) -> float:
    """Vĩ độ trên phép chiếu của bản đồ web, cùng đơn vị với kinh độ."""
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


class Frame:
    """Phép chiếu Mercator của khung bản đồ: ảnh nền WeMap và phần vẽ đè phải dùng chung thì mới khớp."""

    def __init__(self, box: repo.Box):
        west, south, east, north = box
        bottom, top = mercator(south), mercator(north)
        self.scale = 0.95 * min(WIDTH / (east - west), MAP_HEIGHT / (top - bottom))
        self.lng, self.y = (west + east) / 2, (bottom + top) / 2
        self.lat = self._lat(self.y)
        self.span = WIDTH / self.scale  # bề ngang của khung, tính bằng độ kinh
        half = MAP_HEIGHT / 2 / self.scale
        self.view = (
            self.lng - self.span / 2,
            self._lat(self.y - half),
            self.lng + self.span / 2,
            self._lat(self.y + half),
        )
        self.metres = 111320 * math.cos(math.radians(self.lat)) / self.scale  # mét trên một đơn vị giấy

    @staticmethod
    def _lat(y: float) -> float:
        return math.degrees(2 * math.atan(math.exp(math.radians(y))) - math.pi / 2)

    def xy(self, p: Point) -> Point:
        return WIDTH / 2 + (p[0] - self.lng) * self.scale, MAP_HEIGHT / 2 + (
            mercator(p[1]) - self.y
        ) * self.scale


class MapFlow(Flowable):
    """Bản đồ trong báo cáo, Bắc ở trên. Có ảnh nền WeMap thì vẽ đè lên ảnh, không thì tự vẽ đường từ OSM."""

    def __init__(self, sketch: Sketch, base: ImageReader | None = None):
        super().__init__()
        self.width, self.height, self.s, self.base = WIDTH, MAP_HEIGHT, sketch, base
        frame = Frame(sketch.box)
        self.xy, self.metres = frame.xy, frame.metres
        wide = bool(sketch.cells) or self.metres * WIDTH > 9000
        self.roads = [] if base else repo.roads(frame.view, MAJOR if wide else MINOR)
        self.cafes = [] if wide else pois_repo.in_bbox(frame.view, ["cafe"], 2000)

    def trace(self, geometry: dict[str, Any] | None, **paint: int) -> None:
        path = self.canv.beginPath()
        for line in _lines(geometry):
            for i, p in enumerate(line):
                (path.lineTo if i else path.moveTo)(*self.xy(p))
        self.canv.drawPath(path, **paint)

    def draw(self) -> None:
        cv: Canvas = self.canv
        cv.saveState()
        frame = cv.beginPath()
        frame.rect(0, 0, self.width, self.height)
        cv.clipPath(frame, stroke=0)
        cv.setFillColor(HexColor("#f3f4f1"))
        cv.rect(0, 0, self.width, self.height, fill=1, stroke=0)
        if self.base:
            cv.drawImage(self.base, 0, 0, self.width, self.height)
        for geometry, colour, _ in self.s.cells:
            cv.setFillColor(colour)
            cv.setFillAlpha(0.6 if self.base else 1)  # để đọc được đường phố bên dưới
            cv.setStrokeColor(white)
            cv.setLineWidth(0.5)
            self.trace(geometry, fill=1, stroke=1)
        cv.setFillAlpha(1)
        for r in self.roads:
            big = r["highway"] in MAJOR
            cv.setStrokeColor(HexColor("#b3bab4" if big else "#d3d8d3"))
            cv.setLineWidth(1.3 if big else 0.6)
            self.trace(r["geometry"], fill=0, stroke=1)
        if self.s.boundary:
            cv.setStrokeColor(INK)
            cv.setLineWidth(1.6 if self.base else 1.1)
            self.trace(self.s.boundary, fill=0, stroke=1)
        cv.setFillColor(HexColor("#b4532a" if self.base else "#d08a5c"))
        cv.setStrokeColor(white)
        cv.setLineWidth(0.4)
        for c in self.cafes:
            cv.circle(*self.xy((c["lng"], c["lat"])), 2, fill=1, stroke=1)
        cv.setStrokeColor(RUST)
        for geometry, _, chosen in self.s.cells:
            if chosen:
                cv.setLineWidth(2)
                self.trace(geometry, fill=0, stroke=1)
        cv.setLineWidth(1.4 if self.base else 1)
        for centre, radius in self.s.circles:
            cv.circle(*self.xy(centre), radius / self.metres, fill=0, stroke=1)
        for label, p in self.s.pins:
            x, y = self.xy(p)
            cv.setFillColor(BLUE if label == "B" else RUST)
            cv.setStrokeColor(white)
            cv.circle(x, y, 7, fill=1, stroke=1)
            cv.setFillColor(white)
            cv.setFont(font(), 8)
            cv.drawCentredString(x, y - 2.9, label)
        self.ruler(cv)
        cv.restoreState()
        cv.setStrokeColor(LINE)
        cv.setLineWidth(0.6)
        cv.rect(0, 0, self.width, self.height, fill=0, stroke=1)

    def ruler(self, cv: Canvas) -> None:
        target = self.metres * 90
        size = max(s for s in (50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000) if s <= max(50, target))
        length = size / self.metres
        cv.setFillColor(white)
        cv.rect(8, 8, length + 12, 20, fill=1, stroke=0)
        cv.setStrokeColor(INK)
        cv.setLineWidth(1.2)
        cv.line(14, 13, 14 + length, 13)
        cv.setFillColor(INK)
        cv.setFont(font(), 7)
        cv.drawString(14, 17, f"{size // 1000} km" if size >= 1000 else f"{size} m")


def picture(sketch: Sketch, legend: str, base: ImageReader | None) -> KeepTogether:
    source = (
        "Nền bản đồ © WeMap, © OpenStreetMap contributors. Bắc ở trên."
        if base
        else "Bản đồ vẽ từ dữ liệu © OpenStreetMap contributors (ODbL), không phải nền WeMap. Bắc ở trên."
    )
    drawn = MapFlow(sketch, base)
    dots = "Chấm cam: quán cà phê. " if drawn.cafes else ""
    return KeepTogether([Spacer(1, 8), drawn, note(f"{legend} {dots}{source}".strip())])


# ---------- nội dung theo loại dự án ----------
def counts_near(p: Point, radius: int) -> dict[str, Any] | None:
    area = around_repo.catchment(*p, radius)
    if area is None:
        return None
    places = around_repo.places(*p, radius)
    cafes = [r["distance"] for r in places if r["category"] == "cafe"]
    return {
        "n": Counter(r["category"] for r in places),
        "population": count_in_polygon(json.loads(area))["population_estimate"],
        "nearest": min(cafes, default=None),
    }


def ward_block(code: str) -> list[Flowable]:
    p = regions.profile(code)
    if not p:
        return [heading("Địa bàn"), text(f"Địa bàn {code} không còn trong dữ liệu đã nạp.")]
    population = num(p["population"])
    if p["population"] is not None:
        population += f" người, năm {p['pop_period']} ({STATUS.get(p['pop_status'], p['pop_status'])})"
    # Dân số cả thành phố và dân số từng phường đến từ hai nguồn khác nhau
    origin = [s["name"] for s in p["sources"] if s["source_id"] == p["pop_source"]]
    rows = [
        ["Dân số", population],
        ["Diện tích", f"{num(p['area_km2'], 1)} km²"],
        ["Quán cà phê", num(p["n_cafe"])],
        ["Trường học", num(p["n_education"])],
        ["Văn phòng", num(p["n_office"])],
        ["Bến xe, trạm", num(p["n_transit"])],
    ]
    return [
        heading(f"{p['name']} ({code})"),
        grid(rows, [1, 3], header=False),
        note(" ".join([*p["notes"], *(f"Nguồn dân số: {n}." for n in origin)])),
    ]


def ranking_block(plan: MapPlan) -> list[Flowable]:
    codes = list(dict.fromkeys([*([plan.ward] if plan.ward else []), *plan.pins]))
    if not codes:
        return []
    out = rank(plan.weights.model_dump())
    chosen = [r for r in out["results"] if r["geo_code"] in codes]
    if not chosen:
        return []
    keys = list(out["shares"])
    ranked = sum(1 for r in out["results"] if r["eligible"])
    rows = [["Khu vực", "Hạng", "Điểm", *(out["short_labels"][k] for k in keys), "Tin cậy"]]
    for r in chosen:
        ok = r["eligible"]
        parts = [num(r["contributions"].get(k), 1) if ok else "—" for k in keys]
        place = f"{r['rank']}/{ranked}" if ok else "—"
        rows.append([r["name"], place, num(r["score"], 1) if ok else "—", *parts, r["confidence_label"]])
    shares = ", ".join(f"{out['short_labels'][k].lower()} {num(v, 1)}%" for k, v in out["shares"].items())
    return [
        heading("Điểm xếp hạng" if len(chosen) == 1 else f"So sánh {len(chosen)} khu vực"),
        grid(rows, [3, 1.1, 1.1, *[1.5] * len(keys), 1.4]),
        *[text(f"{r['name']}: {r['recommendation']}. {r['reason']}", 8.5, spaceBefore=3) for r in chosen],
        note(
            f"Tỷ trọng đang dùng: {shares}. Các cột ở giữa là số điểm từng phần, cộng lại bằng điểm. {out['disclaimer']}"
        ),
    ]


def point_block(a: Point, b: Point | None) -> list[Flowable]:
    near = {r: counts_near(a, r) for r in (400, 800)}
    head = [heading("Cửa hàng dự kiến (điểm A)"), text(f"Tọa độ vĩ độ, kinh độ: {at(a)}", spaceAfter=4)]
    if b:
        head.append(text(f"Điểm đi B: {at(b)}, cách A {num(distance(a, b))} m đường thẳng.", spaceAfter=4))
    small, big = near[400], near[800]
    if small is None or big is None:
        return [*head, text("Điểm A nằm ngoài các xã, phường đã nạp nên không có số liệu xung quanh.")]
    rows = [["Quanh điểm A, đường thẳng", "400 m", "800 m"]]
    rows += [[name, num(small["n"][k]), num(big["n"][k])] for k, name in CATEGORIES.items()]
    rows.append(
        ["Dân số ước tính", *(num(v and round(v, -2)) for v in (small["population"], big["population"]))]
    )
    nearest = big["nearest"]
    first = f"Quán cà phê gần nhất cách {num(nearest)} m." if nearest is not None else ""
    return [
        *head,
        grid(rows, [3, 1, 1]),
        note(
            f"{first} Số điểm lấy từ OpenStreetMap, có thể thiếu. Dân số chia đều theo diện tích phường, không phải "
            "số kiểm đếm. Vòng 800 m gồm cả vòng 400 m, không cộng hai cột."
        ),
    ]


def checks_block(plan: MapPlan) -> list[Flowable]:
    if not plan.a:
        return []
    found = checklist(*plan.a, plan.category, plan.group, plan.budget)
    if not found:
        return []
    rows = [["Điều cần kiểm tra", "Dữ liệu đang nói gì", "Cách kiểm tra", "Kết quả"]]
    for i in found["items"]:
        rows.append(
            [i["title"], i["evidence"], i["how"], CHECKED.get(plan.checks.get(i["id"], ""), "Chưa kiểm tra")]
        )
    lead = text(found["note"], 8, MUTED, spaceAfter=5, keepWithNext=1)
    return [heading("Xác minh trước khi thuê"), lead, grid(rows, [2, 3, 3, 1.4])]


def map_sketch(plan: MapPlan) -> Sketch | None:
    edge = repo.boundary(plan.ward) if plan.ward else None
    pins = [(name, p) for name, p in (("A", plan.a), ("B", plan.b)) if p]
    if plan.a:
        # B ở xa thì giữ khung quanh A để vẫn đọc được bản đồ
        box = around([p for _, p in pins if distance(plan.a, p) < 5000], 900)
    elif edge:
        box = edge["west"], edge["south"], edge["east"], edge["north"]
    elif pins:
        box = around([p for _, p in pins], 900)
    else:
        return None
    rings = [(plan.a, 400.0), (plan.a, 800.0)] if plan.a else []
    return Sketch(box, edge["geometry"] if edge else None, circles=rings, pins=pins)


def map_story(plan: MapPlan, base: ImageReader | None) -> list[Flowable]:
    choices = [
        ["Ngành", CATEGORIES[plan.category]],
        ["Nhóm khách", f"{persona(plan.group)['label']} (giả định, chưa khảo sát)"],
    ]
    if plan.category == "cafe":
        m = menu(plan.budget)
        fit = f"{len(m['items'])}/{m['total']} món mẫu của các chuỗi nằm trong mức này"
        choices.append(["Ngân sách một ly", f"{num(plan.budget)} đ; {fit}"])
    story: list[Flowable] = [heading("Lựa chọn"), grid(choices, [1, 3], header=False)]

    if sketch := map_sketch(plan):
        legend = ["Viền đen: ranh giới địa bàn."] if sketch.boundary else []
        if sketch.circles:
            legend.append("Vòng đỏ: 400 m và 800 m quanh A.")
        story.append(picture(sketch, " ".join(legend), base))
    if plan.ward:
        story += ward_block(plan.ward)
    story += ranking_block(plan)
    if plan.a:
        story += point_block(plan.a, plan.b)
    return story + checks_block(plan)


def sites_sketch(plan: SitesPlan) -> Sketch:
    c = plan.comparison
    points: list[Point] = [(s.lng, s.lat) for s in c.sites]
    return Sketch(
        around(points, c.radius * 1.25),
        circles=[(p, float(c.radius)) for p in points],
        pins=[(str(i), p) for i, p in enumerate(points, 1)],
    )


def sites_story(plan: SitesPlan, base: ImageReader | None) -> list[Flowable]:
    c = plan.comparison
    rows = [["", "Địa điểm", "Tọa độ", "Dân số ước tính", "Cùng ngành", "Trên 10.000 dân"]]
    for i, s in enumerate(compare(c), 1):
        people = s["population_estimate"]
        rows.append(
            [
                str(i),
                s["name"],
                at((s["lng"], s["lat"])),
                num(people and round(people, -2)),
                num(s["competitors"]),
                num(s["per_10k"], 1),
            ]
        )
    return [
        heading(f"So sánh {len(c.sites)} mặt bằng, bán kính {num(c.radius)} m"),
        text(f"Ngành: {CATEGORIES[c.category]}. Nguồn cạnh tranh: {SUPPLY[c.supply]}.", spaceAfter=4),
        grid(rows, [0.4, 2.6, 2, 1.5, 1.2, 1.4]),
        note(
            "Dân số trong bán kính chia đều theo diện tích phường. Số điểm cùng ngành là dấu hiệu cạnh tranh, "
            "không phải doanh số. Các vòng có thể chồng lấn, không cộng."
        ),
        picture(
            sites_sketch(plan), f"Số trên bản đồ là thứ tự trong bảng. Vòng đỏ: {num(c.radius)} m.", base
        ),
    ]


def grid_sketch(plan: GridPlan) -> Sketch:
    cells = grid_snapshot()["cells"]

    def colour(c: dict[str, Any]) -> Any:
        if c["score"] is None:
            return HexColor("#dfe3e4")
        k = c["score"] / 100
        return HexColor((int(224 - 190 * k) << 16) + (int(240 - 130 * k) << 8) + int(232 - 150 * k))

    corners = [p for c in cells for line in _lines(c["geometry"]) for p in line]
    return Sketch(
        around(corners, 60), cells=[(c["geometry"], colour(c), c["id"] == plan.cell) for c in cells]
    )


def grid_story(plan: GridPlan, base: ImageReader | None) -> list[Flowable]:
    cells = with_parts(grid_snapshot()["cells"])
    order = [c["id"] for c in sorted((c for c in cells if c["score"] is not None), key=lambda c: -c["score"])]
    chosen = next((c for c in cells if c["id"] == plan.cell), None)
    school = "không giới hạn" if not plan.school else f"trong {plan.school} m"
    most = "không giới hạn" if plan.max_other is None else str(plan.max_other)
    story: list[Flowable] = [heading(f"Ô {plan.cell}, phường Cầu Giấy")]
    if not chosen:
        story.append(text("Ô này không còn trong dữ liệu lưới hiện tại."))
    else:
        score = (
            f"{num(chosen['score'], 1)} trên 100, hạng {order.index(plan.cell) + 1}/{len(order)}"
            if chosen["parts"]
            else "chưa chấm điểm"
        )
        rows = [["Điểm", f"{score} ({chosen['confidence']})"]]
        rows += [[p["label"].capitalize(), f"{num(p['points'], 1)}/{p['max']} điểm"] for p in chosen["parts"]]
        rows += [
            ["Điểm hút khách", f"{num(chosen['near'])} điểm trong 400 m"],
            [
                "Quán cà phê",
                f"{num(chosen['other'])} quán trong ô, không tính chuỗi tách riêng để kiểm chứng",
            ],
            ["Trường gần nhất", MISSING if chosen["school"] is None else f"{num(chosen['school'])} m"],
            ["Tâm ô", at((chosen["x"], chosen["y"]))],
        ]
        for a in chosen["nearest"]:
            name = "chưa có tên" if a["name"] == a["category"] else a["name"]
            rows.append(
                [CATEGORIES.get(a["category"], a["category"]), f"{name}, cách {num(a['distance'])} m"]
            )
        story.append(grid(rows, [1, 3], header=False))
    h = grid_snapshot()["holdout"]
    return [
        *story,
        note(f"Điều kiện lọc đã lưu: tối đa {most} quán trong ô, trường học {school}."),
        picture(
            grid_sketch(plan),
            "Ô đậm hơn là điểm cao hơn, ô xám chưa đủ dữ liệu, viền đỏ là ô đã chọn.",
            base,
        ),
        heading("Mức tin cậy của điểm ô"),
        text(
            f"Thử với cửa hàng chuỗi đã tách riêng: {h['top']} ô điểm cao nhất chiếm {num(h['area_pct'], 1)}% diện tích "
            f"phường nhưng chỉ chứa {h['hits']}/{h['sample']} điểm chuỗi. Mẫu nhỏ, điểm chỉ để tham khảo."
        ),
    ]


def _footer(cv: Canvas, doc: Any) -> None:
    cv.setFont(font(), 7.5)
    cv.setFillColor(MUTED)
    cv.drawString(MARGIN, 24, "VietMarket Map · © OpenStreetMap contributors · Chỉ để tham khảo")
    cv.drawRightString(A4[0] - MARGIN, 24, str(doc.page))


def _plan(project: Row) -> MapPlan | SitesPlan | GridPlan:
    plan: MapPlan | SitesPlan | GridPlan = TypeAdapter(Content).validate_python(project["content"])
    return plan


def frame(project: Row) -> dict[str, float] | None:
    """Khung để trình duyệt chụp nền WeMap. None khi dự án không có gì để vẽ hoặc thiếu dữ liệu."""
    plan = _plan(project)
    try:
        if isinstance(plan, MapPlan):
            sketch = map_sketch(plan)
        else:
            sketch = sites_sketch(plan) if isinstance(plan, SitesPlan) else grid_sketch(plan)
    except HTTPException:
        return None
    if not sketch:
        return None
    f = Frame(sketch.box)
    return {"lng": f.lng, "lat": f.lat, "span": f.span, "ratio": WIDTH / MAP_HEIGHT}


def read_image(data: bytes) -> ImageReader:
    """Ảnh do trình duyệt gửi: chỉ nhận JPEG đọc được trọn vẹn và đúng tỷ lệ khung."""
    bad = HTTPException(422, "Ảnh nền bản đồ không hợp lệ.")
    if not data or len(data) > MAX_IMAGE:
        raise bad
    try:
        image = Image.open(BytesIO(data), formats=["JPEG"])
        width, height = image.size
        if not 300 <= width <= 4000 or abs(width / height - WIDTH / MAP_HEIGHT) > 0.03:
            raise bad
        # Lưu lại từ điểm ảnh: bỏ siêu dữ liệu và mọi thứ kèm sau ảnh
        clean = BytesIO()
        image.convert("RGB").save(clean, "JPEG", quality=85)
    except (OSError, ValueError, SyntaxError) as e:
        raise bad from e
    clean.seek(0)
    return ImageReader(clean)


def pdf(project: Row, image: bytes | None = None) -> bytes:
    plan = _plan(project)
    base = read_image(image) if image is not None else None
    made = datetime.now(VIETNAM).strftime("%H:%M ngày %d/%m/%Y")
    saved = project["updated_at"].astimezone(VIETNAM).strftime("%H:%M ngày %d/%m/%Y")
    story: list[Flowable] = [
        text(project["name"], 19, GREEN, spaceAfter=3),
        note(f"Báo cáo dự án, xuất lúc {made}. Lựa chọn lưu lần cuối {saved}; số liệu tính lại lúc xuất."),
    ]
    try:
        if isinstance(plan, MapPlan):
            story += map_story(plan, base)
        elif isinstance(plan, SitesPlan):
            story += sites_story(plan, base)
        else:
            story += grid_story(plan, base)
    except HTTPException as e:  # thiếu gói dữ liệu hoặc điểm nằm ngoài vùng: nói rõ thay vì hỏng cả tệp
        story += [heading("Chưa tính được số liệu"), text(str(e.detail))]
    story += [
        heading("Cách đọc báo cáo"),
        text(
            "Kết quả dùng để thu hẹp lựa chọn trước khi đi xem, không dự báo doanh thu và không phải khuyến nghị "
            "đầu tư. Dữ liệu mở có thể thiếu quán; nơi ghi ít đối thủ có thể chỉ là nơi thiếu dữ liệu."
        ),
        note(
            "Nguồn: điểm và đường © OpenStreetMap contributors (ODbL); địa giới Vietnamese Provinces Database 5.2.0 "
            "(MIT); dân số từng xã, phường tham chiếu theo đề án sắp xếp Hà Nội năm 2025."
        ),
    ]
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=MARGIN - 6,
        rightMargin=MARGIN - 6,
        topMargin=36,
        bottomMargin=42,
        title=project["name"],
        author="VietMarket Map",
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
