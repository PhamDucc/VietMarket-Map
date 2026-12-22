from app.services.menu import prices


def test_budget_boundaries_are_per_item_and_attributed():
    data = prices(35000)
    items = [x for g in data["groups"] for x in g["items"]]
    assert len(data["brands"]) >= 5
    assert len(items) == data["listings"] == sum(b["listings"] for b in data["price_bands"])
    assert all(x["url"].startswith("https://") and x["checked_on"] for x in items)
    assert sum(g["within_budget"] for g in data["groups"]) == sum(x["budget_delta_vnd"] <= 0 for x in items)
    assert any(x["budget_delta_vnd"] == 0 for x in items)
    assert all(x["budget_delta_vnd"] is None for g in prices()["groups"] for x in g["items"])
