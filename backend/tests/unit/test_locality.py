from app.services.locality import samples


def test_bounded_examples_keep_unknowns_off_map():
    wards = [{"name": "Xã Sơn Tây", "geo_code": "00001"}, {"name": "Xã Nam", "geo_code": "00002"}]
    first = dict(
        name="A", site_id="01", registration_code="123", address="Xã Sơn Tây", ward_code="00001", tier="B"
    )
    others = [
        dict(
            first,
            site_id=str(i),
            registration_code=str(i),
            address="Số 1, XÃ SƠN TÂY, Hà Nội",
            tier=None,
            ward_code=None,
        )
        for i in range(10)
    ]
    data = samples(
        wards,
        [first, first, dict(first, site_id="x", registration_code="x", tier="R", ward_code="00002"), *others],
    )
    assert len(data[0]["examples"]) == 5
    assert data[0]["examples"][0]["point_tier"] == "B"
    assert data[0]["examples"][1]["point_tier"] is None
    assert not data[1]["examples"]
