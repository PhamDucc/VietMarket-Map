import pytest

from app.api.v1.endpoints import survey

pytestmark = pytest.mark.db


def test_summary_uses_private_file_and_masks_small_samples(client, tmp_path, monkeypatch):
    path = tmp_path / "survey.csv"
    monkeypatch.setattr(survey, "SURVEY_CSV", path)
    url = "/api/v1/survey/summary"
    assert client.get(url).json()["status"] == "unavailable"
    header = "response_id,age,consent,cluster,segment,wants,ignore\n"
    path.write_text(header + "SYN-A,22,yes,xuan_thuy,sv,fast_service,private\n", encoding="utf8")
    assert client.get(url).json()["overall"] is None
    with path.open("a", encoding="utf8") as f:
        for i in range(4):
            f.write(f"SYN-{i},21,yes,xuan_thuy,sv,fast_service,private\n")
        f.write("SYN-B,25,yes,secretlabel,office_worker,secretlabel,private\n")
    response = client.get(url)
    result = response.json()
    assert result["status"] == "available"
    assert result["sample"]["valid_rows"] == 6
    assert set(result["by_segment"]) == {"student"}
    assert result["overall"]["wants"]["n"] == 5
    assert not any(value in response.text for value in ("private", "SYN-", "secretlabel"))
    path.write_text("age,consent\n22,yes\n", encoding="utf8")
    assert client.get(url).status_code == 503
