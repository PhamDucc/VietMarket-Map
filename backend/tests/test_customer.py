from pipelines.customer_balance import compare_supply, verdict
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


def test_verdict_follows_supply():
    peers = [ward(1), ward(2), ward(4)]
    high = verdict(compare_supply(peers[0], peers))
    assert high.startswith("2,0 quán trên 10.000 dân, trung vị 3 phường có dữ liệu: 1,0.")
    assert "1,0 điểm văn phòng trên km², trung vị: 2,0." in high and "Nguồn cung đã cao" in high
    assert "có thể do dữ liệu thiếu" in verdict(compare_supply(peers[2], peers))
    assert verdict(compare_supply(dict(ward(1), count=0), peers)).startswith("Chưa đủ dữ liệu")


def test_holdout(monkeypatch):
    rows = [ward(i) for i in range(1, 7)]
    points = {w["code"]: [{"name": "Cộng Cà Phê"}, {"name": "Độc lập"}] for w in rows}

    def score(areas, weights=None):
        assert all(a["n_cafe"] == 1 for a in areas)
        return [dict(a, eligible=True, score=i, rank=len(areas) - i) for i, a in enumerate(areas)]

    monkeypatch.setattr("pipelines.customer_validation.score_all", score)
    r = validate(rows, points)
    assert r["sample"] == 6 and r["top"] == r["density_hits"] == r["hits"] == 2
    points["1"].clear()
    assert validate(rows, points) is None


def test_holdout_variants_isolate_the_competition_penalty():
    # Chuỗi nằm ở nơi đông, dễ tiếp cận và nhiều quán khác nhất; mỗi nơi đều 1 km².
    rows = [
        dict(
            ward(i),
            area=1,
            population=1000 * i,
            education=i,
            office=i,
            transit=i,
            count=i * i + (4 if i == 6 else 0),
        )
        for i in range(1, 7)
    ]
    points = {w["code"]: [{"name": "Độc lập"}] * int(w["code"]) ** 2 for w in rows}
    points["6"] = points["6"] + [{"name": "Highlands Coffee"}] * 4
    r = validate(rows, points)
    hits = {v["name"]: v["hits"] for v in r["variants"]}
    assert r["sample"] == 4 and len(hits) == 4
    assert hits["Bỏ phần trừ điểm cạnh tranh"] == hits["Chỉ quy mô khách"] == hits["Chỉ tiếp cận"] == 4
    assert hits["Chỉ mức ít cạnh tranh"] == 0
    assert r["area_pct"] == round(100 * r["top"] / 6, 1) and 0 < r["population_pct"] <= 100
