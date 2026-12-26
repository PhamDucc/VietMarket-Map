from pipelines.customer_transactions import transactions


def test_public_baskets_are_separate_from_city_rankings():
    data = transactions()
    rows = data["baskets"]
    assert sum(r["share_pct"] for r in rows) == 100
    assert [r["share_pct"] * 2 for r in rows] == [154, 37, 9]
    assert rows[1]["mean_vnd"] - rows[0]["mean_vnd"] == 74000
    assert len({d["url"] for d in data["delivery"]}) == 2
    assert all("ward" not in r for r in rows)
