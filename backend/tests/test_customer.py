from pipelines.customer_balance import compare_supply
from pipelines.customer_evidence import evidence
from pipelines.customer_personas import profiles
from pipelines.customer_reviews import reviews
from pipelines.customer_validation import validate


def ward(i):
    return dict(
        code=str(i),
        name=f"Phường {i}",
        area=1,
        population=10000 * i,
        education=i,
        office=i,
        transit=i,
        count=2,
    )


def test_limits():
    row = dict(ward(1), office=0, count=0)
    peers = [row, ward(2), ward(4), dict(ward(9), name="Xã A")]
    result = compare_supply(row, peers)
    assert result["peers"] == 2
    assert result["metrics"]["office"]["reference"] == 3
    assert result["metrics"]["count"]["side"] is None
    assert next(p for p in profiles(row) if p["key"] == "office")["proposal"] is None
    assert all(x["url"].startswith("https://") for x in evidence())
    r = reviews()
    assert len(r["venues"]) == 6 and r["comments"] == 706
    assert r["aspects"][0]["score"] == 7.72


def test_holdout(monkeypatch):
    rows = [ward(i) for i in range(1, 7)]
    points = {w["code"]: [{"name": "Cộng Cà Phê"}, {"name": "Độc lập"}] for w in rows}

    def score(areas):
        assert all(a["n_cafe"] == 1 for a in areas)
        return [dict(a, eligible=True, score=i, rank=len(areas) - i) for i, a in enumerate(areas)]

    monkeypatch.setattr("pipelines.customer_validation.score_all", score)
    r = validate(rows, points)
    assert r["sample"] == 6 and r["top"] == r["density_hits"] == r["hits"] == 2
    points["1"].clear()
    assert validate(rows, points) is None
