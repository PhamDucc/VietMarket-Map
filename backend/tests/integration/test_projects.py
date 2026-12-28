"""Dự án đã lưu: quyền sở hữu, giới hạn theo gói và kiểm tra nội dung."""

import threading
from io import BytesIO

import psycopg
import pytest
from PIL import Image

from app.core.config import get_settings
from app.repositories import accounts as repo
from tests.integration.test_accounts import auth, new_email
from tests.seed import registration

pytestmark = pytest.mark.db
URL = "/api/v1/projects"
WEIGHTS = {"size": 30, "access": 25, "demand": 25, "competition": 20}
MAP = {
    "kind": "map",
    "ward": "00166",
    "ward_name": "Phường Cầu Giấy",
    "group": "transit",
    "budget": 50000,
    "weights": {**WEIGHTS, "competition": 0},
    "pins": ["00166", "00004"],
    "category": "food",
    "radius_m": 800,
    "a": [105.79, 21.03],
    "b": [105.8, 21.04],
    "zone_mode": "motorbike",
    "zone_direction": "outbound",
    "route_mode": "car",
    "checks": {"competition": "issue", "access": "ok"},
}
SITES = {
    "kind": "sites",
    "comparison": {
        "category": "cafe",
        "radius": 500,
        "sites": [{"name": "A", "lng": 105.8, "lat": 21.0}, {"name": "B", "lng": 105.81, "lat": 21.0}],
    },
}
GRID = {"kind": "grid", "cell": "CG-12", "school": 400, "max_other": None}


@pytest.fixture(autouse=True)
def enforced(client, db_url, monkeypatch):
    monkeypatch.setattr(get_settings(), "plans_enforced", True)
    with psycopg.connect(db_url) as conn:
        conn.execute("DELETE FROM auth_attempts")


def account(client, plan: str | None = None) -> tuple[dict[str, str], int]:
    email = new_email()
    client.post("/api/v1/account/register", json=registration(email))
    user = repo.find_user(email)
    assert user
    if plan:
        repo.add_subscription(user["id"], plan, 30, "grant")
    return auth(client, email), user["id"]


def save(client, head, content=MAP, name="Quán thử"):
    return client.post(URL, json={"name": name, "content": content}, headers=head)


@pytest.mark.parametrize(
    "content",
    [
        MAP,
        {**MAP, "category": "cafe", "a": None, "b": None},  # chỉ chọn địa bàn
        {**MAP, "ward": None, "pins": [], "a": None},  # chỉ có điểm B
        {**MAP, "a": [106.7, 10.77]},  # điểm A ngoài vùng dữ liệu
        {"kind": "map", "weights": WEIGHTS},
        {**MAP, "ward": "TEST-A", "pins": ["TEST-A", "TEST-B"], "a": [105.785, 21.035]},
        SITES,
        GRID,  # ô không có trong lưới, hoặc máy chưa có dữ liệu lưới
    ],
)
def test_report_for_every_kind(client, content):
    head, _ = account(client, "pro")
    pid = save(client, head, content, "Quán <b>A&B</b> / 50%").json()["id"]
    r = client.get(f"{URL}/{pid}/report.pdf", headers=head)
    assert r.status_code == 200, r.text
    assert r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"
    assert "no-store" in r.headers["cache-control"]
    assert "filename*=UTF-8''Qu%C3%A1n%20-b-A%26B--b-%20-%2050%25.pdf" in r.headers["content-disposition"]


def test_report_needs_the_owner_and_pro(client):
    free, _ = account(client)
    pid = save(client, free).json()["id"]
    refused = client.get(f"{URL}/{pid}/report.pdf", headers=free)
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "upgrade_required"
    assert client.get(f"{URL}/{pid}/report.pdf").status_code == 401
    stranger, _ = account(client, "pro")
    assert client.get(f"{URL}/{pid}/report.pdf", headers=stranger).status_code == 404


def jpeg(width=1532, height=734, kind="JPEG"):
    out = BytesIO()
    Image.new("RGB", (width, height), "#cde").save(out, kind)
    return out.getvalue()


def test_report_on_a_wemap_image(client):
    head, _ = account(client, "pro")
    pid = save(client, head, {**MAP, "ward": "TEST-A", "a": [105.785, 21.035], "b": None}).json()["id"]
    got = client.get(f"{URL}/{pid}/report/frame", headers=head).json()
    frame = got["frame"]
    assert (frame["lng"], frame["lat"]) == pytest.approx((105.785, 21.035), abs=1e-4)
    assert frame["ratio"] == pytest.approx(1532 / 734, abs=0.01) and 0.02 < frame["span"] < 0.06

    def send(image, saved=got["updated_at"], who=head):
        headers = {**who, "Content-Type": "image/jpeg"}
        return client.post(f"{URL}/{pid}/report.pdf", params={"saved": saved}, content=image, headers=headers)

    r = send(jpeg())
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and b"/DCTDecode" in r.content
    assert b"/DCTDecode" not in client.get(f"{URL}/{pid}/report.pdf", headers=head).content
    # Không phải JPEG, sai tỷ lệ, quá nhỏ, bị cắt cụt, rỗng
    for bad in (b"<script>", jpeg(kind="PNG"), jpeg(800, 800), jpeg(100, 48), jpeg()[:900], b""):
        assert send(bad).status_code == 422
    assert send(jpeg(), saved="2020-01-01T00:00:00Z").status_code == 409
    free, _ = account(client)
    assert send(jpeg(), who=free).status_code == 403
    stranger, _ = account(client, "pro")
    assert send(jpeg(), who=stranger).status_code == 404
    assert client.get(f"{URL}/{pid}/report/frame", headers=stranger).status_code == 404


def test_nothing_to_draw_means_no_frame(client):
    head, _ = account(client, "pro")
    pid = save(client, head, {"kind": "map", "weights": WEIGHTS}).json()["id"]
    assert client.get(f"{URL}/{pid}/report/frame", headers=head).json()["frame"] is None


@pytest.mark.parametrize("content", [MAP, SITES, GRID])
def test_saved_state_comes_back_on_another_device(client, content):
    email = new_email()
    client.post("/api/v1/account/register", json=registration(email))
    made = save(client, auth(client, email), content, "  Quán <b>đầu</b> tiên ")
    assert made.status_code == 201, made.text
    other_device = auth(client, email)
    got = client.get(f"{URL}/{made.json()['id']}", headers=other_device).json()
    assert got["content"] == content and got["name"] == "Quán <b>đầu</b> tiên"


def test_projects_are_private(client):
    owner, _ = account(client)
    stranger, _ = account(client)
    pid = save(client, owner).json()["id"]
    for method, body in (("GET", None), ("PATCH", {"name": "x"}), ("DELETE", None)):
        assert client.request(method, f"{URL}/{pid}", json=body, headers=stranger).status_code == 404
        anon = client.request(method, f"{URL}/{pid}", json=body)
        assert anon.status_code == 401 and anon.json()["detail"]["code"] == "login_required"
    assert client.get(URL, headers=stranger).json()["items"] == []
    assert client.get(URL).status_code == 401 and save(client, {}).status_code == 401
    assert client.get(f"{URL}/{pid}", headers=owner).json()["name"] == "Quán thử"


def test_rename_replace_and_delete(client):
    head, _ = account(client)
    pid = save(client, head).json()["id"]
    renamed = client.patch(f"{URL}/{pid}", json={"name": "Tên mới"}, headers=head).json()
    assert renamed["name"] == "Tên mới" and renamed["content"] == MAP
    moved = client.patch(f"{URL}/{pid}", json={"content": {**MAP, "a": None}}, headers=head).json()
    assert moved["name"] == "Tên mới" and moved["content"]["a"] is None
    assert client.delete(f"{URL}/{pid}", headers=head).status_code == 204
    assert client.get(f"{URL}/{pid}", headers=head).status_code == 404
    assert client.delete(f"{URL}/{pid}", headers=head).status_code == 404


def test_free_keeps_one_and_pro_many(client):
    free, _ = account(client)
    pid = save(client, free).json()["id"]
    full = save(client, free)
    assert full.status_code == 403 and full.json()["detail"]["code"] == "quota_exceeded"
    # Đủ số lượng vẫn cập nhật được; xóa rồi thì lưu được cái mới
    assert client.patch(f"{URL}/{pid}", json={"content": GRID}, headers=free).status_code == 200
    client.delete(f"{URL}/{pid}", headers=free)
    assert save(client, free).status_code == 201
    pro, _ = account(client, "pro")
    assert [save(client, pro).status_code for _ in range(4)] == [201] * 4
    assert client.get(URL, headers=pro).json()["limit"] is None
    assert client.get(URL, headers=free).json()["limit"] == 1


def test_expired_pro_keeps_existing_projects(client, db_url):
    head, user_id = account(client, "pro")
    ids = [save(client, head).json()["id"] for _ in range(3)]
    with psycopg.connect(db_url) as conn:
        conn.execute("DELETE FROM subscriptions WHERE user_id=%s", (user_id,))
    assert save(client, head).status_code == 403
    assert all(client.get(f"{URL}/{i}", headers=head).status_code == 200 for i in ids)
    assert client.patch(f"{URL}/{ids[0]}", json={"name": "Vẫn sửa được"}, headers=head).status_code == 200


def test_parallel_saves_respect_the_limit(client):
    head, _ = account(client)
    codes: list[int] = []
    calls = [threading.Thread(target=lambda: codes.append(save(client, head).status_code)) for _ in range(6)]
    for t in calls:
        t.start()
    for t in calls:
        t.join()
    assert sorted(codes) == [201] + [403] * 5


@pytest.mark.parametrize(
    "content",
    [
        {**MAP, "kind": "khac"},
        {**MAP, "la": 1},
        {**MAP, "a": [200, 21]},
        {**MAP, "a": [105.8]},
        {**MAP, "weights": {"size": 30}},
        {**MAP, "weights": {**WEIGHTS, "size": -1}},
        {**MAP, "pins": ["00166"] * 40},
        {**MAP, "ward": "<script>"},
        {**SITES, "comparison": {**SITES["comparison"], "sites": []}},
        {**GRID, "school": 123},
    ],
)
def test_bad_content_is_rejected(client, content):
    head, _ = account(client)
    assert save(client, head, content).status_code == 422
    assert client.get(URL, headers=head).json()["items"] == []


def test_bad_names_are_rejected(client):
    head, _ = account(client)
    assert [save(client, head, name=n).status_code for n in ("", "   ", "x" * 81, "a\nb")] == [422] * 4


def test_no_limit_when_plans_are_not_enforced(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "plans_enforced", False)
    head, _ = account(client)
    assert [save(client, head).status_code for _ in range(3)] == [201] * 3
    assert client.get(URL).status_code == 401
