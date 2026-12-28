"""Ô lưu dự án, trang danh sách và proxy JSON, với backend giả."""

import json

import httpx
import pytest

from app.config import get_settings
from tests.unit.test_account import backend as account_backend
from tests.unit.test_account import denied, sign_in
from tests.unit.test_routes import _client

PID, SITES_ID, FULL = (f"{n}0000000-0000-4000-8000-000000000000" for n in "123")
MAP = {
    "kind": "map",
    "ward": "00166",
    "ward_name": "Phường Cầu Giấy",
    "weights": {"size": 30, "access": 25, "demand": 25, "competition": 0},
    "pins": ["00166", "00004"],
    "category": "food",
    "radius_m": 800,
    "a": [105.79, 21.03],
    "b": None,
    "zone_mode": "walk",
    "zone_direction": "inbound",
    "route_mode": "walk",
}
NAMED = "attachment; filename=\"vietmarket-du-an.pdf\"; filename*=UTF-8''Qu%C3%A1n.pdf"
STAMP = "2026-12-27T01:00:00+00:00"
PROJECT = {
    "id": PID,
    "name": "<b>Quán</b> thử",
    "content": MAP,
    "created_at": STAMP,
    "updated_at": STAMP,
}
SITES = {
    **PROJECT,
    "id": SITES_ID,
    "content": {"kind": "sites", "comparison": {"radius": 500, "sites": [{}, {}]}},
}


def backend(request: httpx.Request) -> httpx.Response:
    path = request.url.path.removeprefix("/api/v1")
    if not path.startswith("/projects"):
        return account_backend(request)
    if "authorization" not in request.headers:
        return denied(401, "login_required", "projects")
    is_json = request.headers.get("content-type") == "application/json"
    body = json.loads(request.content) if is_json else {}
    if path == "/projects" and request.method == "GET":
        return httpx.Response(200, json={"limit": 1, "items": [PROJECT, SITES]})
    if path == "/projects":
        if body["name"] == "day":
            return denied(403, "quota_exceeded", "projects")
        if not body["name"].strip():
            return httpx.Response(422, json={"detail": []})
        return httpx.Response(201, json={**PROJECT, **body})
    found = {PID: PROJECT, SITES_ID: SITES}.get(path.split("/")[2])
    if not found:
        return httpx.Response(404, json={"detail": "Không tìm thấy dự án này."})
    if path.endswith("/report/frame"):
        frame = {"lng": 105.79, "lat": 21.03, "span": 0.04, "ratio": 2.08}
        if found is SITES:
            return denied(403, "upgrade_required", "export")
        return httpx.Response(200, json={"name": PROJECT["name"], "updated_at": STAMP, "frame": frame})
    if path.endswith("/report.pdf") and request.method == "POST":
        ok = request.content == b"anh" and request.url.params["saved"] == STAMP
        return httpx.Response(200 if ok else 422, content=b"%PDF-wemap")
    if path.endswith("/report.pdf"):
        if found is SITES:  # giả làm tài khoản không có quyền xuất
            return denied(403, "upgrade_required", "export")
        return httpx.Response(200, content=b"%PDF-1.4", headers={"content-disposition": NAMED})
    if request.method == "DELETE":
        return httpx.Response(204)
    if request.method == "PATCH" and not body["name"].strip():
        return httpx.Response(422, json={"detail": []})
    return httpx.Response(200, json={**found, **body})


@pytest.fixture
def client():
    yield from _client(backend)


def save(client, **form):
    return client.post("/ui/projects", data={"name": "Quán", "content": json.dumps(MAP), **form}).text


def test_save_from_map(client):
    assert 'data-denied="login_required"' in save(client)
    sign_in(client)
    html = save(client)
    assert "Đã lưu “Quán”" in html and f'name="project_id" value="{PID}"' in html
    assert 'data-denied="quota_exceeded"' in save(client, name="day")
    # Hết chỗ khi lưu bản sao thì vẫn đang mở dự án cũ
    copied = save(client, name="day", project_id=PID, as_new="1")
    assert "quota_exceeded" in copied and f'value="{PID}"' in copied
    assert "1–80 ký tự" in save(client, name=" ")
    assert "không hợp lệ" in save(client, content="{")
    assert "Không tìm thấy" in save(client, project_id=FULL)


def test_open_on_map(client):
    link = f"/?project={PID}"
    r = client.get(link, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/login?next=/%3Fproject%3D{PID}"
    assert sign_in(client, next=link).headers["location"] == link
    html = client.get(link).text
    config = json.loads(html.split("window.APP_CONFIG = ")[1].split(";</script>")[0])
    assert config["project"] == MAP and "Đang mở “&lt;b&gt;Quán" in html
    for bad in (SITES_ID, FULL, "khong-phai-ma", "../account"):
        page = client.get("/", params={"project": bad})
        assert page.status_code == 200 and "Không mở được dự án" in page.text


def test_studio_link(client):
    link = f"/studio?project={SITES_ID}"
    assert "/login?next=/studio" in client.get(link, follow_redirects=False).headers["location"]
    assert "data-signed-in" not in client.get("/studio").text
    sign_in(client)
    html = client.get(link).text
    assert f'data-project="{SITES_ID}"' in html and "data-signed-in" in html
    assert 'data-project=""' in client.get('/studio?project="><script>').text


def test_project_list(client):
    assert client.get("/projects", follow_redirects=False).headers["location"] == "/login?next=/projects"
    sign_in(client)
    html = client.get("/projects").text
    assert "<b>Quán</b>" not in html and "&lt;b&gt;Quán" in html
    assert "Bản đồ · Phường Cầu Giấy · điểm A · so sánh 2 địa bàn" in html
    assert f'href="/?project={PID}"' in html and f'href="/studio?project={SITES_ID}"' in html
    for action, data in (("rename", {"name": "Mới"}), ("delete", {})):
        r = client.post(f"/projects/{PID}/{action}", data=data, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/projects"
        assert client.post(f"/projects/sai/{action}", data=data).status_code == 404
    assert client.post(f"/projects/{PID}/rename", data={"name": " "}).status_code == 400
    assert client.post(f"/projects/{PID}/delete", headers={"sec-fetch-site": "cross-site"}).status_code == 403


def test_download_report(client):
    link = f"/projects/{PID}/report.pdf"
    r = client.get(link, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login?next=/projects"
    sign_in(client)
    r = client.get(link)
    assert r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"] == NAMED and "no-store" in r.headers["cache-control"]
    r = client.get(f"/projects/{SITES_ID}/report.pdf", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/pricing?feature=export"
    for bad in (FULL, "sai"):
        page = client.get(f"/projects/{bad}/report.pdf", headers={"accept": "text/html"})
        assert page.status_code == 404 and "<html" in page.text
    button = f'href="/projects/{PID}/report"'
    assert button in client.get("/projects").text and button in save(client)


def test_prepare_report_with_wemap(client, monkeypatch):
    page, direct = f"/projects/{PID}/report", f"/projects/{PID}/report.pdf"
    # Chưa có khóa WeMap: tải thẳng bản vẽ từ OSM
    assert client.get(page, follow_redirects=False).headers["location"] == direct
    monkeypatch.setattr(get_settings(), "wemap_access_token", "khoa-thu")
    monkeypatch.setattr(get_settings(), "offline_sdk", False)
    assert client.get(page, follow_redirects=False).headers["location"] == direct  # chưa đăng nhập
    sign_in(client)
    r = client.get(page)
    assert r.status_code == 200 and "no-store" in r.headers["cache-control"]
    assert "<b>Quán</b>" not in r.text and '"span": 0.04' in r.text and "khoa-thu" in r.text
    no_plan = client.get(f"/projects/{SITES_ID}/report", follow_redirects=False)
    assert (
        no_plan.headers["location"] == f"/projects/{SITES_ID}/report.pdf" and "khoa-thu" not in no_plan.text
    )
    assert client.get(f"/projects/{FULL}/report").status_code == 404
    assert client.get("/projects/sai/report").status_code == 404


def test_send_wemap_image(client):
    def send(image, pid=PID, **headers):
        head = {"content-type": "image/jpeg", **headers}
        return client.post(
            f"/projects/{pid}/report.pdf", params={"saved": STAMP}, content=image, headers=head
        )

    assert send(b"anh").status_code == 403
    sign_in(client)
    assert send(b"anh").content == b"%PDF-wemap"
    assert send(b"khac").status_code == 422 and send(b"anh", "sai").status_code == 404
    assert send(b"anh", **{"sec-fetch-site": "cross-site"}).status_code == 403


def test_json_for_studio(client):
    assert client.get("/api/v1/projects").status_code == 401
    sign_in(client)
    assert client.get("/api/v1/projects").json()["limit"] == 1
    assert client.get(f"/api/v1/projects/{PID}").json()["content"] == MAP
    assert client.post("/api/v1/projects", json={"name": "a", "content": MAP}).status_code == 201
    assert client.delete(f"/api/v1/projects/{PID}").status_code == 204
    assert client.delete(f"/api/v1/projects/{FULL}").status_code == 404
    assert client.delete("/api/v1/projects/sai").status_code == 404
    headers = {"origin": "https://xau.test"}
    assert client.delete(f"/api/v1/projects/{PID}", headers=headers).status_code == 403
