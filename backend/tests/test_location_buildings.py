from pipelines.location_buildings import building_keys


def test_require_distinct_building():
    assert building_keys("Tầng 2, Tòa nhà Pacific Place, đường Lý Thường Kiệt") == {"pacific place"}
    assert building_keys("Tòa nhà Pacific Place 2") != building_keys("Pacific Place", True)
    assert not building_keys("Tầng 12, Chung cư cao cấp, tòa A, phường B")
    assert not building_keys("Khu căn hộ trung tâm")
