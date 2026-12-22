from app.services.locality import locality, samples
from pipelines.ward_crosswalk import build, districts


def test_old_address_suggests_only_unique_unsplit_ward():
    from shapely.geometry import box, mapping

    area = box(0, 0, 2, 2)
    old = [
        ["xa do", 1, area.wkt],
        ["xa trung", 2, area.wkt],
        ["  Xã Trùng", 3, area.wkt],
        ["xa khac", 4, box(0, 0, 3, 2).wkt],
    ]
    lookup = build(old, [{"geometry": mapping(area), "properties": {"ma_xa": "00001"}}])
    assert lookup == {"xa do": "00001"}
    assert not districts(lookup, ["Xã Đô, H. B", "Xã Đô, Huyện C"])
    lookup = districts(lookup, ["Xã Đô, H. B"])
    assert locality("X. Đô, H.B, TP.Hà Nội", {}, lookup) == ("00001", "historic_overlap")
    assert locality("Xã Đô, Huyện C, Hà Nội", {}, lookup) is None
    assert locality("Thôn A, Xã Đô, Huyện B, Hà Nội", {}, lookup) == ("00001", "historic_overlap")
    assert locality("Xã Đô, Huyện B, Hà Nội", {"xã đô": "00002"}) is None
    assert locality("Xã Đô, Hà Nội", {"xa do": "00002"}, lookup) == ("00002", "address_text")
    assert locality("Xã Đô, Hà Nam", {"xa do": "00002"}, lookup) is None
    assert locality("TT. Vân Đình, H. Ứng Hòa", {}, {"thi tran van dinh|huyen ung hoa": "00001"}) == (
        "00001",
        "historic_overlap",
    )


def test_corrupt_crosswalk(monkeypatch, tmp_path):
    import pytest
    from fastapi import HTTPException

    from app.services import locality as service

    monkeypatch.setattr(service, "DATA_DIR", tmp_path)
    assert service.historic_names() == {}
    file = tmp_path / "exports/hanoi/ward_crosswalk.json"
    file.parent.mkdir(parents=True)
    file.write_text('{"version":"VN-2025","suggestions":{"a":null}}')
    with pytest.raises(HTTPException) as caught:
        service.historic_names()
    assert caught.value.status_code == 503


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
