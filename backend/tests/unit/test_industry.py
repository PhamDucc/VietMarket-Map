from app.services.industry import hint


def test_never_overwrite_or_promote_conflicts():
    row = dict(name="ABC Cà Phê", variants=1, label="1234", reference_site="x")
    assert hint(dict(row, industry="known")) is None
    assert hint(row) == dict(basis="registration", suggestion="1234", evidence="x")
    assert hint(dict(row, variants=2)) == dict(basis="conflict", suggestion=None, evidence=None)


def test_unambiguous_words_only():
    assert hint(dict(name="SÀN ĐỊA ỐC ABC", variants=0)) == dict(
        basis="name_keyword", suggestion="Bất động sản", evidence="dia oc"
    )
    assert hint(dict(name="Vận tải và Du lịch", variants=0))["basis"] == "keyword_conflict"
    assert hint(dict(name="CA PHE 123", industry=" ", variants=0))["suggestion"] == "Đồ uống"
    for name in ["MyCafePro", "Kinh doanh tổng hợp", "Vật liệu xây dựng", "Thiết bị y tế", "", None]:
        assert hint(dict(name=name, variants=0)) is None
