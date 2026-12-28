from pipelines.coffee_anchors import matches
from pipelines.coffee_gap import gap
from pipelines.coffee_match import reconcile
from pipelines.coffee_prices import benchmark
from pipelines.coffee_score import score, with_parts
from pipelines.coffee_segments import segments
from pipelines.coffee_sources import SOURCES
from pipelines.coffee_stability import compare


def test_coffee_matching():
    a = dict(id="a", key="binh minh", x=105.8, y=21, ward="1", source="osm")
    rows = [
        a,
        dict(a, id="b", x=105.8001, source="market"),
        dict(a, id="c", key=""),
        dict(a, id="d", ward="2"),
    ]
    assert not reconcile([a, dict(a, id="e")])[1]
    assert reconcile(
        [dict(a, key="ca phe hanoi house"), dict(a, id="z", source="market", key="hanoi house cafe")]
    )[1]
    idx, links, near = reconcile(rows)
    assert links == [["b", "a"]] and near == ["c"]
    assert len(idx["1"]) == 2 and len(idx["2"]) == 1


def test_grid_missing_and_filters():
    c = dict(id="a", near=3, other=0, area=62500, school=201)
    rows = score([c, dict(c, id="b", area=20, near=100), dict(c, id="c", near=0)])
    assert score([]) == []
    assert rows[0]["score"] == 100 and rows[1]["score"] is None
    assert not matches(rows, 0, 200)
    assert len(matches(rows, 0, 400)) == 3


def test_grid_parts_add_up_to_the_score():
    base = dict(area=62500, school=100)
    cells = [dict(base, id=str(i), near=1 + i * 7, other=i % 5) for i in range(9)]
    rows = with_parts(score([*cells, dict(base, id="weak", near=0, other=2)]))
    for r in rows[:-1]:
        assert round(sum(p["points"] for p in r["parts"]), 1) == r["score"]
        assert all(0 <= p["points"] <= p["max"] for p in r["parts"])
    assert rows[-1]["score"] is None and rows[-1]["parts"] == []


def test_secondary_signals():
    assert all(s["url"].startswith("https://") for s in SOURCES)
    assert len(segments(dict(education=0, office=2, transit=4))) == 3
    assert sum(p["sample"] for p in benchmark()) == 14
    assert "Thiếu" in gap(dict(count=0))
    assert compare(dict(scenarios=[1], rows=[]))["always"] == []
