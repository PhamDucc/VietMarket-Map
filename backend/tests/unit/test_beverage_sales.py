from pipelines.customer_transactions import transactions


def test_observed_items_have_sources_and_no_double_count():
    data = transactions()["sales"]
    rows = data["rows"]
    assert len({(r["venue"], r["item"]) for r in rows}) == len(rows) == 85
    assert len({r["url"] for r in rows}) == 19
    assert all(r["url"].startswith("https://food.be.com.vn/ha-noi/") for r in rows)
    assert all(r["sold"] >= 0 and (r["price_vnd"] is None or r["price_vnd"] > 0) for r in rows)
    assert sum(r["lower_bound"] for r in rows) == 14
    assert all(r["sold"] == 999 for r in rows if r["lower_bound"])
    assert "doanh thu" in data["note"]
