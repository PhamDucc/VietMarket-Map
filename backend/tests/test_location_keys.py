from pipelines.location_keys import Address, admin, parse


def test_keep_path_numbers():
    assert parse("Phòng 3, Tầng 6, Số nhà 02B, ngách 4, ngõ 33, phố Ngô Quyền, Phường X, Quận Y") == Address(
        "2b", "4", "33", "ngo quyen"
    )
    assert parse("Số 40, Đường Cát Linh") == parse("40 P. Cát Linh")
    assert parse("40A Cát Linh") != parse("40 Cát Linh")
    assert parse("10 Ngõ 12 Phố Huế") != parse("10 Phố Huế")
    assert admin("1 Bưởi, Phường Ngọc Khánh, Quận Ba Đình, Hà Nội") == ("phuong ngoc khanh", "quan ba dinh")


def test_ambiguous():
    for address in [
        "12/34/56 Xã Đàn",
        "Ngõ 23 Thái Hà",
        "1 Tổ 3",
        "10-12 Bưởi",
        "Xã Đàn",
        "Số 3 ngách 5 Trần Phú",
        "0 Huế",
    ]:
        assert parse(address) is None
