from dataclasses import replace

from pipelines.location_confidence import building_conflict, conflict, rank
from pipelines.location_match import Pin, Site


def test_rank_does_not_prove_identity():
    site = Site("1", "Công ty TNHH Minh An", "Số 5 Thái Hà")
    p = Pin("x", "business", "Minh An", "5 Thái Hà", "00001", (105.8, 21), 0.97, "X", "test")
    assert rank(site, [p], "address").method == "brand"
    assert rank(site, [p], "building").score <= 0.75
    assert rank(site, [replace(p, name="Minh An Land")], "address").method == "address"
    assert conflict([p, replace(p, ward="00002")])
    assert conflict([p, replace(p, xy=(105.8003, 21))])
    assert not conflict([p, replace(p, xy=(105.8002, 21))])
    upstairs = Site("2", "Công ty TNHH Minh An", "Tầng 2, Tòa nhà Test Tower, Số 5 Thái Hà")
    assert rank(upstairs, [p], "address").score <= 0.79
    assert building_conflict(upstairs, replace(p, address="Phố Khâm Thiên"))
    assert building_conflict(upstairs, replace(p, address="Ngõ 5 Thái Hà"))
    assert not building_conflict(upstairs, p)
