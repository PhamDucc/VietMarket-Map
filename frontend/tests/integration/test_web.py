"""Trang Jinja2 và các mảnh HTML cho HTMX, gọi một backend thật (dữ liệu mẫu)."""

import json

import pytest

pytestmark = pytest.mark.backend


def test_index_renders_three_columns(client):
    r = client.get("/")
    assert r.status_code == 200
    html = r.text
    assert "VietMarket Map" in html
    assert 'id="map"' in html and 'id="profile"' in html and 'id="rank-form"' in html
    assert "window.APP_CONFIG" in html
    assert "Chưa có token WeMap" in html  # test chạy không có token
    assert "wemap-gl.js" not in html  # không nạp SDK khi chưa có token
    assert "htmx.org@2.0.4" in html


def test_index_has_no_demo_banner(client):
    assert "DỮ LIỆU DEMO" not in client.get("/").text


def test_ui_search_partial(client):
    html = client.get("/ui/search", params={"q": "binh"}).text
    assert 'data-select-area="TEST-B"' in html and "Khu mẫu Bình" in html
    assert "Không có địa bàn khớp" in client.get("/ui/search", params={"q": "zzz"}).text
    assert client.get("/ui/search", params={"q": ""}).text.strip() == ""


def test_ui_profile_partial(client):
    html = client.get("/ui/regions/TEST-A/profile").text
    assert "Khu mẫu Á" in html
    assert "Ước tính" in html
    assert "20.000" in html  # định dạng số kiểu Việt Nam
    assert client.get("/ui/regions/KHONG-CO/profile").status_code == 404


def test_ui_ranking_partial_with_compare(pro_client):
    html = pro_client.post(
        "/ui/ranking",
        data={
            "size": 30,
            "access": 25,
            "demand": 25,
            "competition": 0,
            "pin": ["TEST-A", "TEST-B"],
            "selected": "TEST-A",
        },
    ).text
    assert "Cạnh tranh (trừ điểm) <b>0%</b>" in html
    assert "So sánh 2 khu vực" in html
    assert 'class="active"' in html


def test_ui_ranking_limits_compare_to_five(client):
    pins = ["TEST-A", "TEST-B", "X1", "X2", "X3", "X4"]
    html = client.post("/ui/ranking", data={"pin": pins}).text
    assert "tối đa 5" in html


def test_ui_survey_count_partial(client):
    poly = {
        "type": "Polygon",
        "coordinates": [[[105.78, 21.02], [105.79, 21.02], [105.79, 21.03], [105.78, 21.02]]],
    }
    html = client.post("/ui/survey-count", data={"polygon": json.dumps(poly)}).text
    assert "Dân số ước tính" in html
    assert "không hợp lệ" in client.post("/ui/survey-count", data={"polygon": "{}"}).text


def test_api_proxy_forwards_to_backend(client):
    r = client.get("/api/v1/regions")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    assert {f["properties"]["geo_code"] for f in r.json()["features"]} == {"TEST-A", "TEST-B"}
    assert client.get("/api/v1/pois", params={"bbox": "1,2,3"}).status_code == 400
