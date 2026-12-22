from app.services.industry import hint


def test_never_overwrite_or_promote_conflicts():
    row = dict(name="ABC Cà Phê", variants=1, label="1234", reference_site="x")
    assert hint(dict(row, industry="known")) is None
    assert hint(row) == dict(basis="registration", suggestion="1234", evidence="x")
    assert hint(dict(row, variants=2)) == dict(basis="conflict", suggestion=None, evidence=None)


def test_unambiguous_words_only():
    assert hint(dict(name="SÀN ĐỊA ỐC ABC", variants=0)) == dict(
        basis="name_keyword", suggestion="Bất động sản", evidence="địa ốc"
    )
    for name in ["MyCafePro", "Kinh doanh tổng hợp", "Vận tải và Du lịch", ""]:
        assert hint(dict(name=name, variants=0)) is None
