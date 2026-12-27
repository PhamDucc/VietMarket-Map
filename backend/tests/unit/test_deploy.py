"""Các phần chỉ dùng khi chạy trên Vercel: kho tệp, khóa nội bộ, lưới không cần rasterio."""

import gzip
import json
import sqlite3
import subprocess
import sys

import numpy as np
import pytest
import shapely as sh
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core import datafiles
from app.core.config import Settings
from app.main import create_app
from app.services.raster import region, touched_cells
from app.services.studio_reports import FONT, font
from pipelines import publish_data

STORE = "https://kho-thu.private.blob.vercel-storage.com/ban-1"


class Reply:
    def __init__(self, body: bytes | None):
        self.body, self.status_code = body or b"", 200 if body is not None else 404

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def close(self):
        return None

    def json(self):
        return json.loads(self.body)

    def iter_content(self, size):
        return (self.body[i : i + 7] for i in range(0, len(self.body), 7))


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Gói do publish_data tạo, đặt sau một kho giả; trả (tệp trong gói, thư mục data trống, các lần gọi)."""
    source, empty = tmp_path / "may", tmp_path / "vercel"
    for name in publish_data.REQUIRED:
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode() * 50)
    folder, _ = publish_data.build(source)
    files = {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    calls = []

    def get(url, headers, allow_redirects, **_):
        assert headers == {"Authorization": "Bearer token-gia"} and allow_redirects is False
        calls.append(url.removeprefix(STORE + "/"))
        return Reply(files.get(calls[-1]))

    settings = Settings(data_store_url=STORE + "/", blob_read_write_token=SecretStr("token-gia"))
    monkeypatch.setattr(datafiles, "get_settings", lambda: settings)
    monkeypatch.setattr(datafiles.requests, "get", get)
    monkeypatch.setattr(datafiles, "DATA_DIR", empty)
    monkeypatch.setattr(datafiles, "_manifest", None)
    return files, empty, calls


def test_file_is_fetched_once_and_only_when_needed(store):
    _, empty, calls = store
    path = empty / "processed/coffee.json"
    for _ in range(2):
        assert datafiles.ready(path).read_bytes() == b"processed/coffee.json" * 50
    assert calls == ["manifest.json", "processed/coffee.json.gz"]
    # Tệp kho không có: giữ nguyên cách xử lý thiếu tệp, không gọi thêm
    assert not datafiles.ready(empty / "exports/hanoi/registry_delta.json").exists()
    assert len(calls) == 2


def test_broken_download_leaves_nothing_behind(store):
    files, empty, _ = store
    path = empty / "processed/coffee.json"
    whole = files["processed/coffee.json.gz"]
    for bad in (whole[:-9], files["processed/outlets.sqlite.gz"], b"khong phai gzip", None):
        files["processed/coffee.json.gz"] = bad
        with pytest.raises(datafiles.DataStoreError):
            datafiles.ready(path)
        assert not list(path.parent.glob("*"))
    files["processed/coffee.json.gz"] = whole
    assert datafiles.ready(path).is_file()


def test_store_errors_never_contain_the_token(store, monkeypatch):
    def fail(url, headers, **_):
        raise datafiles.requests.ConnectionError(f"{url} {headers}")

    monkeypatch.setattr(datafiles.requests, "get", fail)
    with pytest.raises(datafiles.DataStoreError) as e:
        datafiles.ready(store[1] / "processed/coffee.json")
    assert "token-gia" not in str(e.value) and e.value.__suppress_context__


def test_local_machine_never_calls_the_store(tmp_path, monkeypatch):
    monkeypatch.setattr(datafiles, "get_settings", lambda: Settings(data_store_url=""))
    monkeypatch.setattr(datafiles.requests, "get", lambda *_, **__: pytest.fail("không được gọi mạng"))
    path = tmp_path / "thieu.json"
    assert datafiles.ready(path) == path


def test_package_version_follows_content(tmp_path):
    for name in publish_data.REQUIRED:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"1")
    first, files = publish_data.build(tmp_path)
    assert publish_data.build(tmp_path)[0] == first and set(files) == set(publish_data.REQUIRED)
    (tmp_path / "raw/hanoi_osm.json").write_bytes(b"2")
    assert publish_data.build(tmp_path)[0] != first
    (tmp_path / "raw/hanoi_osm.json").unlink()
    with pytest.raises(SystemExit, match="hanoi_osm.json"):
        publish_data.build(tmp_path)


def _client(monkeypatch, **settings):
    monkeypatch.setattr("app.main.get_settings", lambda: Settings(**settings))
    return TestClient(create_app())  # không vào lifespan nên không cần database


def test_public_backend_requires_the_key(monkeypatch):
    client = _client(monkeypatch, internal_api_key=SecretStr("khoa-thu"))
    for headers in ({}, {"X-Internal-Key": "sai"}, {"X-Internal-Key": "khóa".encode()}):
        for path in ("/health", "/api/v1/plans"):
            r = client.get(path, headers=headers)
            assert r.status_code == 403 and r.headers["X-Rejected"] == "internal-key"
    good = {"X-Internal-Key": "khoa-thu"}
    assert client.get("/api/v1/plans", headers=good).status_code == 200
    assert (
        client.get("/docs", headers=good).status_code == client.get("/openapi.json", headers=good).status_code
    )
    assert client.get("/openapi.json", headers=good).status_code == 404


def test_vercel_without_a_key_refuses_everything(monkeypatch):
    assert _client(monkeypatch, vercel=True, internal_api_key=None).get("/api/v1/plans").status_code == 503


def test_docker_keeps_working_without_a_key(monkeypatch):
    client = _client(monkeypatch, vercel=False, internal_api_key=None)
    assert client.get("/api/v1/plans").status_code == client.get("/openapi.json").status_code == 200


def test_app_starts_without_rasterio():
    code = "import sys; import app.main; print('rasterio' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_pdf_font_ships_with_the_code():
    assert FONT.is_file() and FONT.with_name("DejaVuSans-LICENSE.txt").is_file()
    assert font() == "VietMarket"


def test_cells_match_exact_intersections():
    rng = np.random.default_rng(7)
    lines = rng.uniform(-95, 95, (60, 2, 2))
    lines[0] = [[-90, 5], [90, 5]]  # ngang
    lines[1] = [[5, -90], [5, 90]]  # dọc
    lines[2] = [[3, 3], [4, 4]]  # nằm gọn trong một ô
    mask = touched_cells(lines, 5, 20)
    rows, cols = np.indices(mask.shape)
    west, north = (cols - 5) * 20.0, (5 - rows) * 20.0
    boxes = sh.box(west, north - 20, west + 20, north)
    inside = sh.length(sh.intersection(boxes[..., None], sh.linestrings(lines))).max(axis=-1) > 1e-9
    assert (mask == inside).all()


def test_region_keeps_holes():
    mask = np.zeros((6, 6), dtype=np.uint8)
    mask[1:4, 1:4] = 1
    mask[2, 2] = 0
    area = region(mask, 3, 20)
    assert area.area == 8 * 400 and len(area.interiors) == 1
    assert area.bounds == (-40, -20, 20, 40)


def test_public_package_has_no_directory_or_prices(tmp_path):
    for name in (*publish_data.REQUIRED, *publish_data.OPTIONAL):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"1")

    def index(name, columns, rows, stats, extra=""):
        path = tmp_path / "processed" / name
        path.unlink()
        with sqlite3.connect(path) as db:
            db.executescript(f"CREATE TABLE records({columns}); CREATE TABLE stats(payload TEXT); {extra}")
            db.executemany(f"INSERT INTO records VALUES({','.join('?' * len(rows[0]))})", rows)
            db.execute("INSERT INTO stats VALUES(?)", (json.dumps(stats),))
        db.close()
        return path

    market = [
        ("sale", "BÍ MẬT GIÁ", "nguồn B", 105.8),
        ("rent", "x", "nguồn B", None),
        ("food", "Quán", "nguồn A", 105.8),
    ]
    layers = [{"key": k, "total": 1, "points": 1} for k in ("food", "rent", "sale")]
    original = index(
        "market_expansion.sqlite",
        "layer,name,source,lon",
        market,
        {"layers": layers, "total": 3, "points": 2, "sources": [["nguồn A", "a"], ["nguồn B", "b"]]},
    )
    outlets = [
        ("base", "CÔNG TY KÍN", "00001", "business", 105.8, 21.0),
        ("business", "Tiệm sửa xe", "00001", "business", 105.8, 21.0),
        ("food", "Quán", "00002", "food", 105.9, 21.1),
    ]
    index(
        "outlets.sqlite",
        "layer,name,ward,sector,lon,lat",
        outlets,
        {"wards": [{"code": "00001"}, {"code": "00002"}], "total": 3, "merged": 1},
        "CREATE TABLE aliases(a); INSERT INTO aliases VALUES('HN-1'); CREATE TABLE suggestions(a);",
    )
    before = original.read_bytes()
    folder, files = publish_data.build(tmp_path, public=True)
    assert original.read_bytes() == before
    assert not publish_data.DIRECTORY & set(files) and not list(folder.rglob("tam*"))
    assert set(files) | publish_data.DIRECTORY == {*publish_data.REQUIRED, *publish_data.OPTIONAL}

    def read(name):
        raw = gzip.decompress((folder / "processed" / (name + ".gz")).read_bytes())
        for hidden in ("BÍ MẬT GIÁ", "CÔNG TY KÍN", "HN-1"):
            assert hidden.encode() not in raw  # không còn cả trong vùng trống của tệp
        (tmp_path / "doc.sqlite").write_bytes(raw)
        db = sqlite3.connect(tmp_path / "doc.sqlite")
        stats = json.loads(db.execute("SELECT payload FROM stats").fetchone()[0])
        db.close()
        return stats

    stats = read("market_expansion.sqlite")
    assert [x["key"] for x in stats["layers"]] == ["food"] and stats["total"] == stats["points"] == 1
    assert stats["sources"] == [["nguồn A", "a"]]
    stats = read("outlets.sqlite")
    assert stats["total"] == 2 and stats["merged"] == 0 and stats["sectors"] == {"business": 1, "food": 1}
    assert [w["business"] for w in stats["wards"]] == [1, 0]
    assert [w["business_rank"] for w in stats["wards"]] == [1, 0]
    assert publish_data.build(tmp_path)[0] != folder
