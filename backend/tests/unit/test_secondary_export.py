import csv
import io

from fastapi.testclient import TestClient

from app.api.v1.endpoints import scoring
from app.main import app
from app.services.secondary import scenario


def test_secondary_export_preserves_ranking_and_missing_values(monkeypatch):
    rows = [
        dict(
            geo_code=f"{i:05}",
            name=" =Bad()" if i == 1 else "Phường Mẫu",
            area_km2=1,
            residents=i * 10,
            measures={
                key: dict(value=i, source="OSM", collected_on="2026-04-01")
                for key in (["access", "anchors", "competition"] if i else ["access", "anchors"])
            },
        )
        for i in range(4)
    ]
    full = scenario(rows, "sample")
    monkeypatch.setattr(scoring, "secondary", lambda codes: scenario(rows, "sample", codes))
    client = TestClient(app)
    response = client.get("/api/v1/scoring/secondary.csv?codes=00001&codes=00000")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.content.startswith(b"\xef\xbb\xbf")
    result = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert len(result) == 2
    first, missing = result
    source = next(r for r in full["results"] if r["geo_code"] == "00001")
    assert first["ma_xa"] == "00001" and first["ten"].startswith("'")
    assert first["diem"] == str(source["score"]) and first["hang"] == str(source["rank"])
    assert first["competition_ky"] == "2026-04-01" and first["residents_don_vi"] == "người/km²"
    assert first["loc_ma_xa"] == "00001|00000"
    assert first["so_dia_ban_du_dieu_kien"] == "3"
    assert missing["thieu_chi_tieu"] == "competition"
    assert missing["diem"] == missing["hang"] == missing["competition_mat_do"] == ""
    assert "business_mat_do" not in first
    assert client.get("/api/v1/scoring/secondary.csv?" + "&".join(["codes=00001"] * 127)).status_code == 422
