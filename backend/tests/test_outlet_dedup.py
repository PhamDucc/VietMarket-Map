from pipelines.outlet_dedup import dedup, same


def test_shared_locations():
    a = dict(
        id="a",
        layer="business",
        name="Tiệm Bình An",
        address="5 Phố A Hà Nội",
        ward="01",
        lon=105.8,
        lat=21,
        subtype="shop",
        search="a",
    )
    b = dict(a, id="b", lon=105.8001)
    assert same(a, b)
    for change in [dict(name="A khác"), dict(ward="02"), dict(address="6 Phố A Hà Nội"), dict(lat=21.1)]:
        assert not same(a, {**b, **change})
    assert not same(dict(a, layer="base"), dict(b, layer="additional"))
    assert not same(dict(a, layer="base", registration=""), dict(a, layer="base", registration=""))
    assert same(dict(a, layer="base", registration="01"), dict(a, layer="base", registration="01"))
    assert not same(dict(a, layer="base", registration="01"), dict(a, layer="base", registration="02"))
    assert dedup([a, b])[1] == [("b", "a")]
